# Sharpie

> Self-hostable AI prompt playground with local LLM support

Build, test, and share AI prompts with zero API costs. Run entirely on your machine with Docker.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Docker](https://img.shields.io/badge/Docker-Ready-blue)](https://www.docker.com/)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](http://makeapullrequest.com)

## Features

- **One-command setup** - `docker-compose up` and you're running
- **Fully self-hosted** - Your prompts never leave your machine
- **Zero API costs** - Uses local Ollama models (qwen2.5:3b by default)
- **OpenAI-compatible support** - Optionally connect OpenAI, LM Studio, vLLM, or any compatible endpoint
- **Share & Fork** - Generate shareable URLs for any prompt
- **Export & Import** - Download prompts as JSON and load them back later
- **Prompt history** - Recent runs are saved in your browser so you can revisit them
- **Real-time streaming** - Watch AI responses generate live
- **Stop generation** - Cancel an in-progress response and keep the partial output
- **Markdown rendering** - Beautiful formatted responses with syntax highlighting and copyable code blocks
- **GPU accelerated** - Leverages your NVIDIA GPU automatically
- **No dependencies** - Everything runs in Docker containers

## Screenshots

### Main Interface
![Main UI](screenshots/main-ui.png)

### Response 
![Streaming](screenshots/response-streaming.png)
![Raw](screenshots/response-raw.png)
![Markdown](screenshots/response-markdown.png)

### Fork & Share
![Click Fork to copy link to rework on prompt](screenshots/click-fork-to-rework.png)
![Click Share to copy link with response](screenshots/click-share-to-copy.png)

### History
![Prompt history](screenshots/prompt-history.png)

### Backend
![Fast API Backend](screenshots/fast-backend.png)

### Settings
![Model Picker Settings](screenshots/settings.png)

## Quick Start

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed
- 10GB free disk space (for Ollama model)
- (Optional) NVIDIA GPU with CUDA support

### Installation

```bash
# Clone the repository
git clone https://github.com/heyrtl/sharpie.git
cd sharpie

# Start all services
docker-compose up --build
```

That's it! Open **http://localhost:5173** in your browser.

First run takes 5-10 minutes to download the Qwen2.5-3B model (~2GB).

## Usage

### Basic Workflow

1. **Write your prompts** - System and user prompts in the editor
2. **Run** - Press `Cmd/Ctrl + Enter` or click "Run Prompt"
3. **Share** - Click "Share" to get a shareable URL
4. **Fork** - Click "Fork" to create a copy and modify
5. **Export** - Click "Export" to download the prompt and response as JSON

### Sharing Prompts

Share URLs like `http://localhost:5173?p=abc123` with anyone running Sharpie. They can:
- View your prompt
- Run it with their local model
- Fork and modify it

### Switching Models

1. Click the model pill in the header (or the settings icon)
2. Select from available models
3. Ollama models are auto-detected from your instance

### Using an OpenAI-Compatible Provider (Optional)

Sharpie can also talk to any OpenAI-compatible chat completions API, such as OpenAI, LM Studio, vLLM, or a hosted gateway. Set these on the backend:

```bash
OPENAI_BASE_URL=https://api.openai.com/v1   # or http://host.docker.internal:1234/v1 for LM Studio
OPENAI_API_KEY=sk-...                        # optional for local servers
OPENAI_MODELS=gpt-4o-mini,gpt-4o             # optional, if the server has no GET /models
```

Remote models show up in the model picker with an `openai/` prefix (for example `openai/gpt-4o-mini`). Ollama continues to work as before.

## Architecture

```
Frontend (React + Vite)
    ↓
Backend (FastAPI)
    ↓
Ollama (Local LLM)
    ↓
SQLite (Prompt Storage)
```

- **Frontend**: React app with real-time streaming UI
- **Backend**: FastAPI server handling prompts and streaming
- **Ollama**: Local LLM inference with GPU acceleration
- **SQLite**: Embedded database for saved prompts

## Configuration

### Using Different Models

Pull any Ollama model:

```bash
docker exec -it sharpie-ollama ollama pull llama3.2:3b
docker exec -it sharpie-ollama ollama pull mistral:7b
```

Then select it in Settings.

### Environment Variables

Copy `.env.example` to `.env` and customize:

```bash
OLLAMA_HOST=http://ollama:11434
DATABASE_PATH=/app/data/sharpie.db
```

### GPU Support

GPU is auto-detected. To disable GPU and run CPU-only, remove the `deploy` section from `docker-compose.yml`.

## Development

### Project Structure

```
sharpie/
├── backend/           # FastAPI server
│   ├── main.py       # API routes
│   ├── database.py   # SQLite handlers
│   ├── models.py     # Pydantic models
│   └── utils.py      # Helpers
├── frontend/          # React app
│   └── src/
│       ├── App.jsx
│       ├── components/
│       └── utils/
└── docker-compose.yml
```

### Running Locally (without Docker)

**Backend:**
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

Make sure Ollama is running separately.

### Running Backend Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

## Troubleshooting

### Port Already in Use

Change ports in `docker-compose.yml`:

```yaml
ports:
  - "8001:8000"  # Backend
  - "5174:5173"  # Frontend
```

### Ollama Model Not Downloading

Manually pull the model:

```bash
docker exec -it sharpie-ollama ollama pull qwen2.5:3b
```

### GPU Not Detected

Check NVIDIA Docker runtime:

```bash
docker run --rm --gpus all nvidia/cuda:11.0-base nvidia-smi
```

If it fails, you may need to install `nvidia-container-toolkit`.

### Out of Disk Space

The Ollama model requires ~2GB. Free up space or use a smaller model:

```bash
docker exec -it sharpie-ollama ollama pull qwen2.5:0.5b
```

## Contributing

Contributions are welcome! Here's how:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Development Setup

See [CONTRIBUTING.md](CONTRIBUTING.md) for detailed setup instructions.

## Roadmap

- [x] OpenAI-compatible API support (OpenAI, LM Studio, vLLM, and more)
- [x] Prompt history
- [ ] Prompt versioning
- [ ] Collaborative editing
- [x] Export prompts as JSON
- [ ] Prompt analytics
- [ ] Browser extension
- [ ] Model comparison view

## Security

See [SECURITY.md](SECURITY.md) for security considerations and best practices.

## License

MIT License - see [LICENSE](LICENSE) for details.

## Author

**Ratul Rahman** ([@heyrtl](https://twitter.com/heyrtl))

- Website: [ratul-rahman.com](https://ratul-rahman.com)
- GitHub: [@heyrtl](https://github.com/heyrtl)
- Twitter: [@heyrtl](https://twitter.com/heyrtl)

## Acknowledgments

- [Ollama](https://ollama.ai/) for local LLM inference
- [FastAPI](https://fastapi.tiangolo.com/) for the backend framework
- [React](https://react.dev/) for the frontend
- [Qwen](https://qwen.ai/) team for the excellent small language models

## Star History

If you find this useful, consider giving it a star!

---

Built with care for the prompt engineering community.