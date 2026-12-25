# Avalon

**Local-First Multi-Agent & Inference Orchestration Platform**

### Your AI Architecture. Your Hardware. Your Rules.

**Avalon** is an independently engineered, local-first AI platform designed to orchestrate multi-agent workflows, dynamic model routing, and real-time voice interaction on consumer-grade hardware.

Built on a strict *Privacy by Design* philosophy, Avalon decouples complex agentic automation from commercial cloud dependencies while maintaining enterprise-grade governance and extensibility.

![screenshot1](./docs/readme/screenshot2.png)

---

## Core Capabilities

* **Multi-Agent Architecture:** Deploy specialized agents with distinct system personas, tailored skill sets, and scoped tool permissions.
* **Custom Workflows & Autonomous Execution:** Design deterministic and agent-driven workflows triggered interactively or via an integrated task scheduler (e.g., automated daily news briefings, intelligent inbox triage).
* **Dynamic LLM Orchestration & Multiplexing:** Run multiple language models concurrently and switch models dynamically per operation—even mid-conversation. Automated VRAM/RAM multiplexing loads and unloads models on demand based on the active use case.
* **Model Context Protocol (MCP) Integration:** Standardized tool execution layer connecting agents to local capabilities and external services, including web search, email operations, file systems, and audio pipelines.
* **Interactive Companion Interface:** Central desktop hub combining rich text interaction, live audio calls, and optional visual persona representations as the primary human-in-the-loop touchpoint.
* **Real-Time Voice Interaction (TTS/STT):** Low-latency local speech-to-text and text-to-speech pipelines enabling natural, hands-free audio calls with agents.
* **Granular Authorization & Governance:** Role- and capability-based access control governing which agents and workflows may invoke sensitive tools or external APIs.

---

## System Architecture

Avalon follows a modular, decoupled architecture optimized for local sovereignty and deterministic control boundaries:

* **Orchestration & Backend:** Asynchronous Python/FastAPI service layer managing agent lifecycles, state persistence, and the internal scheduling engine.
* **Inference & Hardware Multiplexing:** Hardware-aware model router coordinating local inference backends (e.g., Ollama / `llama.cpp`), dynamically balancing VRAM constraints across active chat, background tasks, and audio models.
* **Tooling Layer (MCP):** Native Model Context Protocol servers exposing isolated, schema-validated capabilities to agents without prompt-injection bloat.
* **Security & External Integrations:** Explicit opt-in authorization model. External services (such as optional read-only Gmail access via Google OAuth 2.0) are strictly scoped, user-authorized, and isolated from core local execution.
* **Client & Companion Layer:** Cross-platform desktop application (built with Tauri) serving as the interactive companion interface (visual or text-only), backed by local storage for full data ownership of conversation histories, workflow definitions, and logs.
* **Client & Persistence**: Cross-platform desktop client (built with Tauri) backed by local storage for full data ownership of conversation histories, workflow definitions, and logs.


---

## Privacy & Data Governance

Avalon requires no hosted AI backend for core inference, scheduling, or storage. External network calls occur exclusively when an explicitly authorized workflow or MCP tool (e.g., web search or OAuth-connected email retrieval) is invoked by the user or a scheduled task.

For details regarding optional external integrations and Google OAuth 2.0 scope handling, please refer to the [Privacy Policy](privacy.md).

---

## Project Status & Contact

Avalon is an active, non-commercial software engineering project serving as a reference architecture for local-first agentic systems. There is no public hosted service or commercial offering.

For technical inquiries or questions regarding OAuth integrations, please contact the maintainer via the support address listed on the Google OAuth consent screen.

---

## Screenshots

**Chat Window**

![Chat Window](./docs/readme/screenshot2.png)

**LLM Multiplexing (Free Model Choice)**

![Model Choice](docs/readme/model-choose.png)

`models.yaml`

```yaml
ollama_servers:
- key: xyz1
  base_url: http://1.2.3.4:8000
  models:
  - key: default
    model: gemma4:12b
    num_ctx: 32768
    tool_support: true
    long_term_memory: true
    visible: true
    think_mode: false
- key: xyz1
  base_url: http://1.2.3.5:8000
  models:
  - key: bonsai-ternary-qwen3.8:27b
    model: prism-ml/Ternary-Bonsai-2.5-27B-GGUF:Q2_0
    num_ctx: 32768
    tool_support: true
    long_term_memory: true
    visible: true
    think_mode: true
```

**Custom Companions**

![Companion](./docs/readme/companion.png)

**Scheduled Tasks**

![Management Tasks](docs/readme/management-tasks.png)