# MAYA - Terminal AI Companion

A local AI companion that listens, supports, and helps you through tough times.

## Requirements

- Python 3.8+
- [Ollama](https://ollama.ai) installed and running

## Quick Start

```bash
python3 maya.py
```

## Configuration

Edit `config.json` to customize:

| Setting | Description | Default |
|---------|-------------|---------|
| `model` | Ollama model to use | gemma3:4b |
| `temperature` | Creativity (0-1) | 0.7 |
| `max_tokens` | Max response length | 512 |
| `system_prompt` | Maya's personality | (see file) |

## Commands

- `quit` / `exit` / `q` - End the chat
- `clear` - Reset conversation history

## Logs

Logs are saved to: `~/Projects/MAYA/logs/`

## Available Models

```bash
ollama list          # List installed models
ollama pull llama3  # Download more models
```
