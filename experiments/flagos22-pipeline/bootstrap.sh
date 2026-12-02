#!/usr/bin/env bash
set -euo pipefail
# Runs only inside the disposable demo container.
test -d /work/cache
export PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple
apt-get update
apt-get install -y --download-only zlib1g-dev libxml2-dev
mkdir -p /work/cache/native-tools
cp /var/cache/apt/archives/*.deb /work/cache/native-tools/
apt-get install -y --no-download zlib1g-dev libxml2-dev
dpkg-query -W > /work/results/dpkg-build-environment.txt
python3 -m pip download -d /work/cache/build-tools \
  'setuptools==76.0.0' 'setuptools-scm==9.2.2' 'wheel==0.46.2' \
  'cmake==3.31.6' 'ninja==1.11.1.4' 'pybind11==3.0.1' 'lit==18.1.8' \
  'pytest==8.4.2' 'packaging==26.0' 'PyYAML==6.0.1' 'SQLAlchemy==2.0.44'
python3 -m pip install --no-index --find-links /work/cache/build-tools \
  'setuptools==76.0.0' 'setuptools-scm==9.2.2' 'wheel==0.46.2' \
  'cmake==3.31.6' 'pybind11==3.0.1' 'lit==18.1.8' 'pytest==8.4.2' \
  'packaging==26.0' 'PyYAML==6.0.1' 'SQLAlchemy==2.0.44'
python3 -m pip freeze > /work/results/build-environment.txt
cat /opt/maca/Version.txt > /work/results/maca-version.txt
g++ --version > /work/results/cxx-version.txt
