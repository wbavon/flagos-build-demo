# FlagOS 2.2 source build and release-gate experiment

This directory is an isolated experiment in `wbavon/flagos-build-demo`, a fork of
`flagos-ai/build-infra`. GitHub Actions are disabled. Existing upstream workflows
and recipes are unchanged. Commands below run only in a new workspace and new
containers; no production CI, SVT, Harbor or PyPI API is called.

The profile rebuilds FlagTree, FlagGems, FlagCX and vLLM-plugin-FL from pinned
source. MetaX SDK, vendor PyTorch, LLVM and the proprietary Triton backend plugin
remain external binary inputs. FlagGems is packaged from Python/Triton source;
its kernels are JIT-compiled during GPU tests. The non-CUDA vLLM plugin is a
Python wheel. The image profile uses Ubuntu 24.04 / glibc 2.39; its native wheels
are not certified for an Ubuntu 22.04 host environment. This is not a complete source rebuild of the vendor software stack.

## Files

- `input-lock.json`: source/fork commits, dependency graph and immutable base.
- `prepare.py`: archives and submodule download; records SHA256 in downloads.json.
- `bootstrap.sh`, `build.py`: native build tools and per-component recipes.
- `Containerfile`: an experiment image containing the newly built artifacts.
- `test_gpu.py`: actual JIT compilation and direct FlagGems kernels against CPU references.
- `test_allreduce.cpp`: two-rank FlagCX AllReduce with elementwise correctness checks.
- `pipeline.py`, `test_pipeline.py`: four-stage local gates and negative tests.
- `adapters.py`: offline BuildInfo/SVT contract examples; no HTTP calls.
- `docs/architecture.mmd`: proposed platform architecture.

## Local gate tests

```bash
cd experiments/flagos22-pipeline
python3 -m unittest -v test_pipeline.py
```

The tests reject missing/zero/skipped/failed gates, wrong candidates or hardware
profiles, outdated evidence, altered artifacts, floating refs and stage skips.
Promotion replay is idempotent. The demo uses a single writer and local files;
production needs authenticated runners, signatures and transactional publication.

`python3 run_builds.py` prints the dependency order. Adding
`--container <flagos22-demo-builder>` executes that order in the named sandbox.

## Source build on a MetaX host

Use a fresh directory, for example `/data/wbavon-flagos22-demo-<run-id>`, and copy
this directory there. Create `cache`, `sources`, `wheels`, `logs`, `results`, and
`scripts`; place Python and shell scripts under `scripts` and keep the lock and
Containerfile at the workspace root. Set `RUN_ROOT` to this new directory.

```bash
python3 scripts/prepare.py "$RUN_ROOT"
docker run -d --name flagos22-demo-builder --cpus 4 --memory 32g \
  --pids-limit 2048 -v "$RUN_ROOT:/work" --entrypoint /bin/bash \
  harbor.baai.ac.cn/flagos-dev/flagos3-maca38@sha256:c66e2ea45e7a728e15b82fc216bc2af6588d7c2545a6d43870376792cc415a65 \
  -c 'exec tail -f /dev/null'
docker exec flagos22-demo-builder bash /work/scripts/bootstrap.sh
docker exec flagos22-demo-builder python3 /work/scripts/build.py FlagTree
docker exec flagos22-demo-builder python3 /work/scripts/build.py FlagCX
docker exec flagos22-demo-builder python3 /work/scripts/build.py FlagGems
docker exec flagos22-demo-builder python3 /work/scripts/build.py vllm-plugin-FL
docker exec flagos22-demo-builder bash /work/scripts/build_native_test.sh
docker build --network=none \
  --build-arg BASE_IMAGE=harbor.baai.ac.cn/flagos-dev/flagos3-maca38@sha256:c66e2ea45e7a728e15b82fc216bc2af6588d7c2545a6d43870376792cc415a65 \
  -f "$RUN_ROOT/Containerfile" -t wbavon/flagos22-demo:source-candidate "$RUN_ROOT"
```

The first dependency resolution records the acquired files. Retain the cache and
its hashes to replay precisely; an online bootstrap alone is not a hermetic build.
The experiment image retains the vendor development base, so it is intentionally
larger than a production runtime image. Production should reuse build-infra's
separate builder/runtime packaging.

The 2.2 MetaX source snapshot needs `metax-tablegen.patch` to declare the generated
McTLE headers as a dependency of TritonGPUIR. Its checksum is recorded in the lock;
the upstream repository is unchanged. Keep this patch under `scripts/`.

## GPU test

Confirm the selected GPU is unused before starting. Set both visibility variables
to that host GPU. The test requires exactly one visible device.

```bash
docker run --rm --name flagos22-demo-test --cpus 4 --memory 16g \
  --device /dev/dri --device /dev/mxcd \
  -e CUDA_VISIBLE_DEVICES="$DEMO_GPU" -e MACA_VISIBLE_DEVICES="$DEMO_GPU" \
  -e TRITON_CACHE_DIR=/tmp/flagos-demo-triton \
  -v "$RUN_ROOT/results:/results" \
  wbavon/flagos22-demo:source-candidate \
  -c 'python3 -m pytest -v /opt/flagos-demo/tests/test_gpu.py --junitxml=/results/gpu.xml'
```

## Four-stage policy demo

Run all final-image suites after checking both GPUs are available. Omit `--execute`
to review the commands:

```bash
python3 scripts/run_tests.py --root "$RUN_ROOT" \
  --image wbavon/flagos22-demo:source-candidate \
  --gpu "$DEMO_GPU" --peer-gpu "$DEMO_PEER_GPU" --execute
```

Once actual artifacts and test reports have been sealed into `artifact-set.json`
and `gate-report.json`, run the stages in order:

```bash
python3 scripts/pipeline.py --root "$RUN_ROOT" ci
python3 scripts/pipeline.py --root "$RUN_ROOT" daily
python3 scripts/pipeline.py --root "$RUN_ROOT" weekly
python3 scripts/pipeline.py --root "$RUN_ROOT" official
```

`seal_run.py --root "$RUN_ROOT" --image-id <full-image-config-id>` creates these
objects from the wheels, resolved downloads and actual `results/{unit,gpu,repeat,communication,install}.xml`
JUnit reports. Run every suite against the final image before sealing.

These are sandbox policy stages. They do not establish the production Weekly
model/long-duration matrix or authorize a FlagOS official release. Local image
config IDs are not registry manifest digests. Registry promotion must separately
verify unchanged manifest/index digests.


## Recorded run

[Measured results and checksums](results/20261202/README.md): 82 passed test items,
including a fresh-container repeat of 33 GPU checks. Two-rank AllReduce checks
three sizes with three repeats each. Four local tags preserve the image config ID
and every layer; official-stage replay is idempotent.

After final-image tests, seal the files and reports, run all four gates and create
local demo tags with:

```bash
python3 scripts/promote_local.py --root "$RUN_ROOT" \
  --image wbavon/flagos22-demo:source-candidate
```

This command contains no registry push operation.
