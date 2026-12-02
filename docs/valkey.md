# `valkey` — the job queue

## Why we use it

An AI analysis takes about 20 seconds or more. If the api did that work inside the web request, the browser would wait, and it could time out.

So the work is split:

1. The api saves a job (`pending`) and puts a small message, "run job X", into a **queue**.
2. The api answers the browser right away.
3. The **worker** takes the message from the queue and does the long work in the background.

**Valkey** holds that queue.

Valkey is a free, open-source fork of Redis. It speaks the same protocol as Redis, so Celery uses it with a normal `redis://` address.

> بالعربي: الـ queue زي طابور. الـ api بيحط فيه الشغل، والـ worker بياخد منه واحدة واحدة. كده الموقع ما بيستناش الشغل التقيل.

## Configuration in `docker-compose.yml`

```yaml
valkey:
  image: valkey/valkey:8
  ports:
    - "127.0.0.1:6379:6379"
  healthcheck:
    test: ["CMD", "valkey-cli", "ping"]
```

| Setting | Why |
|---|---|
| `image: valkey/valkey:8` | Official Valkey image. It works with no extra configuration |
| `ports: 6379:6379` | The default Redis/Valkey port. Exposed only so you can look inside from Windows if you want. The api and worker reach it as `valkey:6379` |
| `healthcheck: valkey-cli ping` | Answers `PONG` when ready. The api and worker wait for this |
| No volume | On purpose. The queue only holds short messages. The real job state is saved in PostgreSQL (`jobs` table), so nothing important is lost if Valkey restarts |

## Who uses it and how

Both the api and the worker get this from compose:

```yaml
VALKEY_URL: redis://valkey:6379/0
```

| Part | Meaning |
|---|---|
| `redis://` | Valkey speaks the Redis protocol |
| `valkey` | The service name, used as the hostname |
| `6379` | The port |
| `/0` | Database number 0 (Valkey has 16 small databases, 0 to 15) |

- The api sends a job with `run_analysis.delay(job_id)`.
- The worker is created with `Celery("advisor", broker=VALKEY_URL)`, so it listens on the same queue.

## Why Valkey?

It runs in a container, needs no cloud account or internet, is free, and is tiny (a few MB of memory).
