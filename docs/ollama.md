# `ollama` + `ollama-pull` — local embeddings

## Why we use it

To search research notes by meaning, every note (and every search question) must be turned into a **vector** (384 numbers). This is called an **embedding**.

**Ollama** runs the model `all-minilm` (`all-MiniLM-L6-v2`) on your own computer.

- It's small (about 45 MB) and fast on a CPU, so no GPU is needed.
- It's free: no cost per call, unlike OpenAI embeddings.
- Your research text doesn't leave your computer for this step.

The LLM itself (the "thinking" part) still uses OpenAI. Only embeddings are local.

> بالعربي: الـ embedding model بيحوّل النص لأرقام بس، مش بيكتب كلام. علشان كده model صغير يكفي ويشتغل على الـ CPU عادي.

## Configuration in `docker-compose.yml`

```yaml
ollama:
  image: ollama/ollama:latest
  volumes:
    - ollama_data:/root/.ollama
  ports:
    - "127.0.0.1:11435:11434"
  healthcheck:
    test: ["CMD", "ollama", "list"]

ollama-pull:
  image: ollama/ollama:latest
  environment:
    OLLAMA_HOST: http://ollama:11434
  entrypoint: ["ollama", "pull", "${EMBED_MODEL}"]
  depends_on:
    ollama:
      condition: service_healthy
  restart: "no"
```

### `ollama` (the server)

| Setting | Why |
|---|---|
| `image: ollama/ollama` | Official image. It runs the Ollama server, which serves models over HTTP |
| `ollama_data:/root/.ollama` | Downloaded models are saved here, so they're downloaded only once, not on every start |
| `ports: 11435:11434` | Ollama listens on its default port 11434 inside Docker. On Windows it is published as **11435**, because the Ollama desktop app (if installed) already uses 11434. Test it from Windows at `http://localhost:11435`. The api uses `http://ollama:11434` |
| `healthcheck: ollama list` | Works only when the server is up. `ollama-pull` waits for this |

### `ollama-pull` (a one-time helper)

Ollama starts with **no models**. This small container downloads the model, then exits.

| Setting | Why |
|---|---|
| Same image as `ollama` | It already contains the `ollama` command, so we don't need another image |
| `OLLAMA_HOST: http://ollama:11434` | Tells the `ollama` command to talk to the **server container**, not to itself |
| `entrypoint: ollama pull ${EMBED_MODEL}` | Downloads the model named in `.env` (`all-minilm`) into the server |
| `depends_on: service_healthy` | Waits until the server is ready before pulling |
| `restart: "no"` | It's a job, not a server. When it finishes, it should stay stopped. If the model is already there, the pull finishes in a second |

> بالعربي: من الطبيعي إنك تلاقي `ollama-pull` حالته `Exited (0)`. ده معناه إنه خلّص شغله بنجاح.

## How the code uses it

- In [backend/app/services/embeddings.py](../backend/app/services/embeddings.py), the code calls `POST {OLLAMA_URL}/api/embed` with `{"model": EMBED_MODEL, "input": text}` and gets back 384 numbers.
- `OLLAMA_URL=http://ollama:11434` is set in compose for the api and worker.
- `EMBED_MODEL=all-minilm` comes from `.env`.

## Important: model and vector size must match

`all-minilm` gives **384** numbers, and the database column is `vector(384)`.
If you change `EMBED_MODEL` to another model (for example `nomic-embed-text`, which gives 768), you must also change the column size and re-embed all old notes. Otherwise saving fails.

## Useful commands

| Command | What it does |
|---|---|
| `docker compose exec ollama ollama list` | Shows the downloaded models |
| `docker compose logs ollama-pull` | Shows whether the model download worked |
