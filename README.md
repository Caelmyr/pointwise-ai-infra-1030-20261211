# Concord

Concord pairs two independently submitted reviews of speech clips and hands a versioned CSV dataset to a training customer. It uses Python 3.11 and the standard library.

```sh
export PYTHONPATH=src
python3 -m concord demo
python3 -m concord bench --rows 1400
python3 -m concord fuzz --seed 61
python3 -m unittest discover -s tests
```

## Run a real review

```sh
python3 -m concord --db station.sqlite dictionary register samples/current.json
python3 -m concord --db station.sqlite dictionary register samples/old.json
python3 -m concord --db station.sqlite board freeze samples/station.json
python3 -m concord --db station.sqlite forms submit samples/full.json
printf '{"board":"station"}' | python3 -m concord --db station.sqlite report summary
printf '{"board":"station","export":"run01"}' | python3 -m concord --db station.sqlite export create
python3 -m concord --db station.sqlite client update samples/desk.json
printf '{"client":"desk","export":"run01","request":"first"}' | python3 -m concord --db station.sqlite pickup collect
```

Use the returned ticket and client name in `pickup download`. `pickup history` lists that client's prior claims. Each command opens the same database anew. Remove the database or use a fresh path to run the examples with a different input. The rulebook and field reference are in `docs/`.

`python3 -m concord serve --port 8080` starts the local API. Use `GET /healthz`, `GET /routes` or `POST /review/<group>/<operation>` with the same JSON used by the CLI.

## Container

Run `docker compose up --build`. The service listens locally on port 21297 and stores the review database on a named volume. The base image is Python 3.11 slim.
