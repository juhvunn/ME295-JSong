# Reproduction image (F8): Python 3.12.15 + ngspice 41 from conda-forge + the pinned packages.
# NOT build-tested: Docker was not available on the machine the results were produced on (2026-12-08).
# No secrets: .dockerignore keeps .env out, and nothing here needs Claude. The image regenerates the tables from
# the committed run archives (repro/runs/*.tar.xz) without any LLM call:
#   docker build -t me295-repro .
#   docker run --rm me295-repro                                   # extract runs, regenerate, compare (minutes)
#   docker run --rm me295-repro python -m scripts.reproduce_tables --with-sims    # + ngspice re-simulations
#   docker run --rm me295-repro python -m pytest -q               # quick test suite
FROM mambaorg/micromamba:1.5.10

COPY --chown=$MAMBA_USER:$MAMBA_USER environment.yml requirements-lock.txt /tmp/env/
# pywin32 is skipped on Linux by its environment marker in requirements-lock.txt
RUN micromamba create -y -n me295 -f /tmp/env/environment.yml && micromamba clean -a -y
ENV ENV_NAME=me295 MPLBACKEND=Agg PYTHONIOENCODING=utf-8

WORKDIR /app
COPY --chown=$MAMBA_USER:$MAMBA_USER . /app
# On Linux the console binary is "ngspice" (config.yaml comment); changed only inside the image.
RUN sed -i 's/^  executable: "ngspice_con"/  executable: "ngspice"/' config.yaml \
    && grep -q '^  executable: "ngspice"' config.yaml \
    && test ! -e .env

CMD ["/bin/bash", "-c", "python -m scripts.package_runs --extract && python -m scripts.reproduce_tables"]
