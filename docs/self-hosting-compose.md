# Self-hosting on one machine with Docker Compose

`deploy.docker-compose.yaml` is layered on top of `dev.docker-compose.yaml` for a machine
that other people use or reach. Compared with dev mode it:

- publishes ports on `127.0.0.1` only (change with `BIND_ADDRESS`);
- stores recordings, audio chunks and debug screenshots in a bundled S3-compatible store
  ([SeaweedFS](https://github.com/seaweedfs/seaweedfs)), so no AWS account is needed;
- creates the bucket on first start;
- accepts a host name other devices use (`PUBLIC_HOST`) and puts it in recording download links.

It still runs the development settings (Django `runserver`, `DEBUG=True`). Use it on a
trusted private network such as a Tailscale tailnet, not on the public internet.

## Setup

1. Build and create `.env` as in the README's development steps.
2. Add the storage settings to `.env` (pick your own random keys):

   ```
   AWS_RECORDING_STORAGE_BUCKET_NAME=attendee-recordings
   AWS_ACCESS_KEY_ID=<random string>
   AWS_SECRET_ACCESS_KEY=<random string>
   # Optional:
   # PUBLIC_HOST=box.example.ts.net   # name other devices use for this machine
   # BIND_ADDRESS=127.0.0.1           # address published ports listen on
   # APP_PORT=8000
   # S3_PORT=9000
   ```

   Leave `AWS_ENDPOINT_URL` and `ALLOWED_HOSTS` out: the deploy file sets them.

3. Start, then run migrations once:

   ```sh
   make deploy-up
   docker compose -f dev.docker-compose.yaml -f deploy.docker-compose.yaml exec attendee-app-local python manage.py migrate
   ```

The app is at `http://localhost:8000`. Recording links look like
`http://s3.localhost:9000/...` and open in a browser on the same machine.

## Reaching it from other devices (Tailscale)

Set `PUBLIC_HOST` to the machine's tailnet name, restart with `make deploy-up`, and proxy both
ports on the tailnet only:

```sh
tailscale serve --bg --http=8000 http://127.0.0.1:8000
tailscale serve --bg --http=9000 http://127.0.0.1:9000
```

Devices on the tailnet then use `http://<PUBLIC_HOST>:8000`, and recording links become
`http://<PUBLIC_HOST>:9000/...`. Tailscale encrypts the traffic. Turn a proxy off with
`tailscale serve --http=8000 off`. Do not use `tailscale funnel`: it would publish the app
on the internet.

Inside the Docker network `PUBLIC_HOST` is a name of the store, so bots upload to the same
URL that browsers download from. Containers reach the app by service name, not by
`PUBLIC_HOST`.

## Data

Stored files live in the Docker volume `s3`, the database in `postgres`. `make deploy-down`
keeps them; `docker compose ... down -v` deletes them.
