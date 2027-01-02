FROM python:3.14
WORKDIR /bot
COPY . /bot
RUN apt-get update -qq && apt-get install ffmpeg -y
# Keep this version in sync with the Poetry hooks in .pre-commit-config.yaml.
RUN python -m pip install --no-cache-dir poetry==2.5.3
RUN make setup
CMD make run
