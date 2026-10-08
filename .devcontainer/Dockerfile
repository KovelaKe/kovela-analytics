# The sandbox's "app" container: Microsoft's ready-made Python 3.11 image, with one fix.
# The image lists Yarn's package source, whose signing key has expired. That breaks
# `apt-get update`, and so the remote-login add-on in devcontainer.json failed to install
# (found on 8 Oct 2026). We don't use Yarn, so its source is removed.
FROM mcr.microsoft.com/devcontainers/python:1-3.11-bookworm
RUN rm -f /etc/apt/sources.list.d/yarn.list
