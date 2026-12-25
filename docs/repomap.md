# Avalon RepoMap

Arbeitsindex für Frieda: Impact-Analyse, Implementierungsplanung, Abhängigkeitsnavigation und Auswahl der vor einer Änderung zu prüfenden Dateien. Keine autoritative Dokumentation: Vor jeder Umsetzung Quellcode prüfen. Nur aus akzeptiertem Endstand inkrementell aktualisieren; bei strukturellem Drift Repository neu analysieren.

## File Tree

```
.
├── AGENTS.md
├── AIDER_INSTRUCTIONS.md
├── .aider.model.settings.yml
├── .clinerules
├── .codex
│   ├── avalon-coder.md
│   └── avalon-reviewer.md
├── deploy
│   ├── backend
│   │   ├── avalon-backend.service
│   │   ├── deploy.sh
│   │   └── install-service.sh
│   ├── data
│   │   └── voices/ (WAV/TXT-Referenzen, requirements.txt)
│   ├── faster_qwen3_tts
│   │   ├── app.py
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   ├── README.md
│   │   └── voices/ (WAV-Referenzen und TXT-Transkripte)
│   ├── frontend
│   │   ├── deploy.sh
│   │   └── README.md
│   ├── operations
│   │   └── security
│   │       └── setup-avalon-users.sh
│   ├── blueprints
│   │   ├── desktop
│   │   │   ├── avalon-dev.desktop
│   │   │   └── avalon.desktop
│   │   └── user
│   │       ├── agents
│   │       │   ├── christl
│   │       │   │   └── portrait.png
│   │       │   ├── dorothea
│   │       │   │   └── portrait.png
│   │       │   ├── frieda
│   │       │   │   ├── default.png
│   │       │   │   ├── greeting.wav
│   │       │   │   ├── listening.png
│   │       │   │   ├── portrait.png
│   │       │   │   ├── speaking.png
│   │       │   │   └── thinking.png
│   │       │   ├── iris
│   │       │   │   └── portrait.png
│   │       │   └── kassandra
│   │       │       └── portrait.png
│   │       ├── agents.yaml
│   │       ├── assets
│   │       │   └── unknown-portrait.png
│   │       ├── avalon.sqlite
│   │       ├── config.yaml
│   │       ├── models.yaml
│   │       ├── user
│   │       │   └── user-portrait.png
│   │       ├── user-settings.yaml
│   │       ├── workflows
│   │       │   ├── daily-news.yaml
│   │       │   └── gmail-organization.yaml
│   │       └── workflows.yaml
│   ├── build_faster_qwen3_tts_container.sh
│   ├── dev
│   │   └── install-editable-avalon.sh
│   └── install-desktop-entry.sh
├── docs
│   ├── adrs
│   │   ├── 00-architecture-high-level.md
│   │   ├── 01-desktop-process-architecture.md
│   │   ├── 02-frontend-vue.md
│   │   ├── 03-backend-fastapi.md
│   │   ├── 04-local-llm-runtime.md
│   │   ├── 05-loopback-http-communication.md
│   │   ├── 06-native-gemma-audio.md
│   │   ├── 08-incremental-repo-map-as-ai-working-index.md
│   │   ├── 09-prompt2code-source-patching.md
│   │   └── 10-mcp-as-unified-capability-interface.md
│   ├── api
│   │   ├── fastapi.md
│   │   ├── mcp.md
│   │   └── openapi.json
│   ├── dev
│   │   ├── aider-sample-call.md
│   │   └── way-of-working-frieda2frieda-with-local-llm-bootstrap.md
│   ├── letter-of-intend.md
│   ├── p2c-how-to.md
│   ├── pm
│   │   └── way-of-working.md
│   ├── readme
│   │   └── screenshot1.png
│   ├── repomap.md
│   └── req
│       ├── authorization-model.ods
│       ├── features
│       │   ├── 01-text-chat.md
│       │   ├── 02-audio-spike.md
│       │   ├── 03-agents.md
│       │   ├── 04-web-search.md
│       │   └── 05-auth-model.md
│       └── scree-mocks
│           └── companion-with-chat.odp
├── frontend
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── src
│   │   ├── App.vue
│   │   ├── assets
│   │   │   └── watermark.png
│   │   ├── ChatWindow.vue
│   │   ├── components
│   │   │   ├── confirmationGridModel.ts
│   │   │   ├── ConfirmationGrid.vue
│   │   │   ├── MarkdownComposerEditor.vue
│   │   │   ├── MarkdownComposer.vue
│   │   │   ├── MarkdownMessage.vue
│   │   │   ├── TaskEditor.vue
│   │   │   ├── TasksView.vue
│   │   │   └── WorkflowDecorator.vue
│   │   ├── composables
│   │   │   └── useTransientChat.ts
│   │   ├── env.d.ts
│   │   ├── main.ts
│   │   ├── ManagementWindow.vue
│   │   ├── services
│   │   │   ├── agents.ts
│   │   │   ├── appLifecycle.ts
│   │   │   ├── audioCallBinding.ts
│   │   │   ├── companionState.ts
│   │   │   ├── backendLifecycle.ts
│   │   │   ├── backend.ts
│   │   │   ├── chatExport.ts
│   │   │   ├── chatWindow.ts
│   │   │   ├── confirmationWindow.ts
│   │   │   ├── dialogSpeech.ts
│   │   │   ├── dialogTextSegments.ts
│   │   │   ├── eventBroker.ts
│   │   │   ├── externalLinks.ts
│   │   │   ├── inputShape.ts
│   │   │   ├── messageTime.ts
│   │   │   ├── runtimeWarmup.ts
│   │   │   ├── streamingAudio.ts
│   │   │   ├── windowDrag.ts
│   │   │   └── windowTitle.ts
│   │   ├── styles.css
│   │   ├── types
│   │   │   └── chat.ts
│   │   └── uiConfig.ts
│   ├── tsconfig.app.json
│   ├── tsconfig.json
│   ├── tsconfig.node.json
│   └── vite.config.ts
├── .geminiignore
├── GEMINI.md
├── .gitignore
├── MEMORY.md
├── playwright.config.ts
├── pyproject.toml
├── README.md
├── .rgignore
├── scripts
│   ├── aider
│   │   ├── gemini-lite.sh
│   │   ├── gemini-pro.sh
│   │   ├── qwen14b.sh
│   │   └── qwen7b.sh
│   ├── base
│   │   ├── create-model-cpu-offload.sh
│   │   ├── create-model-ctx32k.sh
│   │   ├── prompt2code.py
│   │   ├── test-data
│   │   │   ├── atomic-failure.p2c
│   │   │   ├── file-create-delete.p2c
│   │   │   ├── sandbox-escape.p2c
│   │   │   ├── sequential.p2c
│   │   │   ├── string-remove.p2c
│   │   │   └── string-replace.p2c
│   │   └── test_prompt2code.py
│   ├── diff.sh
│   ├── get-file-list.sh
│   ├── inline-patch.sh
│   ├── others
│   │   ├── adrs.sh
│   │   ├── all-code.sh
│   │   ├── config_flo.sh
│   │   ├── lines-of-code.sh
│   │   ├── start-backend.sh
│   │   ├── start-frontend.sh
│   │   └── x_config_ingrid.sh
│   ├── p2c.py
│   ├── patch.sh
│   ├── repomap-file-tree.sh
│   ├── run-coder.sh
│   ├── run-fix-findings.sh
│   ├── run-init.sh
│   ├── run-reviewer.sh
│   └── start-tauri.sh
├── .serena
│   ├── memories
│   │   └── memory_maintenance.md
│   └── project.yml
├── spikes
│   ├── tts_audio8
│   │   ├── annett_moeller.pt
│   │   ├── annett_moeller.txt
│   │   ├── annett_moeller.wav
│   │   ├── gabriele_pietermann.pt
│   │   ├── gabriele_pietermann.txt
│   │   ├── gabriele_pietermann.wav
│   │   ├── josie.pt
│   │   ├── josie.txt
│   │   ├── josie.wav
│   │   ├── luise_helm.pt
│   │   ├── luise_helm.txt
│   │   ├── luise_helm.wav
│   │   ├── README.md
│   │   ├── requirements.txt
│   │   └── run.py
│   ├── imaplib
│   │   ├── helpers.py
│   │   ├── spike-results.md
│   │   ├── test_gmail_read.py
│   │   └── test_mailbox_read.py
│   ├── tavily
│   │   ├── README.md
│   │   ├── results.txt
│   │   └── tavily_news_extract_spike.py
│   ├── tts_comparison
│   │   ├── config.json
│   │   ├── __init__.py
│   │   ├── README.md
│   │   ├── requirements.txt
│   │   ├── run.py
│   │   └── texts.json
│   └── whisper_cpu
│       ├── requirements.txt
│       ├── test_transcribe.py
│       └── transcribe.py
├── src
│   └── avalon
│       ├── alembic
│       │   ├── env.py
│       │   ├── script.py.mako
│       │   └── versions
│       │       ├── 0001_create_chat_schema.py
│       │       ├── 0002_add_auto_title_attempted.py
│       │       ├── 0003_add_chat_pinned.py
│       │       ├── 0004_add_context_compression_state.py
│       │       ├── 0005_add_authorization_schema.py
│       │       ├── 0006_reconcile_agent_permission_identity.py
│       │       ├── 0007_add_attachments.py
│       │       ├── 0008_add_workflow_executions.py
│       │       ├── 0009_generalize_conversation_messages.py
│       │       ├── 0010_remove_workflow_runtime_token.py
│       │       ├── 0011_add_agent_name.py
│       │       ├── 0012_remove_principal_entity.py
│       │       ├── 0013_add_agent_icon.py
│       │       ├── 0014_add_message_agent_id.py
│       │       ├── 0015_add_web_read_history.py
│       │       ├── 0016_technical_messages.py
│       │       ├── 0017_add_scheduled_tasks.py
│       │       ├── 0018_add_task_message_sources.py
│       │       ├── 0019_add_chat_task_unread_status.py
│       │       ├── 0020_add_chat_search.py
│       │       ├── 0021_add_agent_memories.py
│       │       ├── 0022_add_chat_summary.py
│       │       ├── 0023_add_system_task_type.py
│       │       ├── 0024_add_chat_updated_at.py
│       │       ├── 0025_add_recall_chat_search.py
│       │       ├── 0026_clear_agent_memories.py
│       │       ├── 0027_chat_model_settings.py
│       │       ├── 0028_tool_call_results.py
│       │       ├── 0029_remove_title_flags.py
│       │       └── 0030_remove_legacy_web_ai_results.py
│       ├── backend
│       │   ├── agents_config.py
│       │   ├── api
│       │   │   ├── __init__.py
│       │   │   ├── router.py
│       │   │   ├── routes
│       │   │   │   ├── admin.py
│       │   │   │   ├── agents.py
│       │   │   │   ├── assets.py
│       │   │   │   ├── attachments.py
│       │   │   │   ├── audio.py
│       │   │   │   ├── authorization.py
│       │   │   │   ├── chat.py
│       │   │   │   ├── chats.py
│       │   │   │   ├── events.py
│       │   │   │   ├── health.py
│       │   │   │   ├── __init__.py
│       │   │   │   ├── llm.py
│       │   │   │   ├── runtime.py
│       │   │   │   ├── tasks.py
│       │   │   │   ├── tts.py
│       │   │   │   ├── ui.py
│       │   │   │   └── workflows.py
│       │   │   └── schemas.py
│       │   ├── application
│       │   │   ├── chat_service.py
│       │   │   └── __init__.py
│       │   ├── audio
│       │   │   ├── capture.py
│       │   │   ├── __init__.py
│       │   │   └── input.py
│       │   ├── authorization
│       │   │   ├── exceptions.py
│       │   │   ├── guard.py
│       │   │   ├── __init__.py
│       │   │   ├── permissions.py
│       │   │   ├── requests.py
│       │   │   ├── runtime.py
│       │   │   └── types.py
│       │   ├── commands
│       │   │   ├── agent.py
│       │   │   ├── base.py
│       │   │   ├── factory.py
│       │   │   ├── help.py
│       │   │   ├── __init__.py
│       │   │   ├── llm_set.py
│       │   │   ├── parser.py
│       │   │   └── registry.py
│       │   ├── config.py
│       │   ├── __init__.py
│       │   ├── mail
│       │   │   ├── body.py
│       │   │   ├── gmail.py
│       │   │   ├── __init__.py
│       │   │   ├── manager.py
│       │   │   └── providers.py
│       │   ├── main.py
│       │   ├── mcp
│       │   │   ├── client.py
│       │   │   ├── content.py
│       │   │   ├── file.py
│       │   │   ├── __init__.py
│       │   │   ├── mail.py
│       │   │   ├── memories.py
│       │   │   ├── music.py
│       │   │   ├── recall_memory.py
│       │   │   ├── security.py
│       │   │   ├── server.py
│       │   │   ├── tool_results.py
│       │   │   ├── web.py
│       │   │   └── workflow.py
│       │   ├── models_config.py
│       │   ├── music
│       │   │   ├── __init__.py
│       │   │   ├── player.py
│       │   │   └── playlist.py
│       │   ├── persistence
│       │   │   ├── attachment_repository.py
│       │   │   ├── authorization_repository.py
│       │   │   ├── chat_embedding_repository.py
│       │   │   ├── chat_repository.py
│       │   │   ├── database.py
│       │   │   ├── memory_repository.py
│       │   │   ├── migrations.py
│       │   │   ├── models.py
│       │   │   ├── music_repository.py
│       │   │   ├── scheduled_task_repository.py
│       │   │   ├── tool_call_repository.py
│       │   │   ├── web_read_history_repository.py
│       │   │   └── workflow_execution_repository.py
│       │   ├── runtime
│       │   │   ├── base.py
│       │   │   ├── __init__.py
│       │   │   ├── llama_cpp.py
│       │   │   └── ollama.py
│       │   ├── secrets_config.py
│       │   ├── services
│       │   │   ├── agent_assignment.py
│       │   │   ├── attachments.py
│       │   │   ├── audio_call.py
│       │   │   ├── audio_creation.py
│       │   │   ├── audio_text_chat.py
│       │   │   ├── companion_events.py
│       │   │   ├── chat_events.py
│       │   │   ├── chat_embeddings.py
│       │   │   ├── chat_operations.py
│       │   │   ├── chat_summary.py
│       │   │   ├── chat.py
│       │   │   ├── context_compression.py
│       │   │   ├── embeddings.py
│       │   │   ├── file_copy.py
│       │   │   ├── markdown_chunker.py
│       │   │   ├── memories.py
│       │   │   ├── music.py
│       │   │   ├── notification_hub.py
│       │   │   ├── recall_memory.py
│       │   │   ├── scheduled_task_executor.py
│       │   │   ├── scheduled_tasks.py
│       │   │   ├── semantic_search.py
│       │   │   ├── tavily_news.py
│       │   │   ├── tavily_web.py
│       │   │   ├── text_limits.py
│       │   │   ├── think_mode_decision.py
│       │   │   ├── tool_result_context.py
│       │   │   ├── tool_runner.py
│       │   │   ├── tool_summary.py
│       │   │   ├── tts.py
│       │   │   ├── web_content.py
│       │   │   ├── web_search.py
│       │   │   ├── workflow_events.py
│       │   │   └── workflows.py
│       │   ├── state.py
│       │   ├── stt
│       │   │   ├── __init__.py
│       │   │   └── whisper.py
│       │   ├── tts
│       │   │   ├── base.py
│       │   │   ├── factory.py
│       │   │   ├── __init__.py
│       │   │   └── faster_qwen3_tts.py
│       │   ├── user_config.py
│       │   ├── user_settings.py
│       │   ├── workflow_confirmations.py
│       │   └── workflows_config.py
│       ├── client
│       │   ├── avalon_api
│       │   │   ├── admin.py
│       │   │   ├── agents.py
│       │   │   ├── assets.py
│       │   │   ├── attachments.py
│       │   │   ├── audio.py
│       │   │   ├── authorization.py
│       │   │   ├── _base.py
│       │   │   ├── chat.py
│       │   │   ├── chats.py
│       │   │   ├── health.py
│       │   │   ├── __init__.py
│       │   │   ├── llm.py
│       │   │   ├── runtime.py
│       │   │   ├── schemas.py
│       │   │   ├── tasks.py
│       │   │   ├── tts.py
│       │   │   ├── ui.py
│       │   │   └── workflow_executions.py
│       │   ├── avalon_mcp
│       │   │   ├── _base.py
│       │   │   ├── content.py
│       │   │   ├── file.py
│       │   │   ├── __init__.py
│       │   │   ├── mail.py
│       │   │   ├── memories.py
│       │   │   ├── models.py
│       │   │   ├── music.py
│       │   │   ├── web.py
│       │   │   └── workflow.py
│       │   ├── client.py
│       │   ├── http.py
│       │   └── __init__.py
│       ├── __init__.py
│       ├── shared
│       │   ├── api_schemas.py
│       │   ├── config.py
│       │   ├── __init__.py
│       │   ├── mail_models.py
│       │   └── service_models.py
│       └── workflows
│           ├── client.py
│           ├── confirmation.py
│           ├── confirmation-test.py
│           ├── create-podcast-list.py
│           ├── execution_manager.py
│           ├── gmail-organizer.py
│           ├── __init__.py
│           ├── news-flash.py
│           ├── podcasts.py
│           ├── test_mcp_create_audio.py
│           └── test-workflow.py
├── src-tauri
│   ├── build.rs
│   ├── capabilities
│   │   └── default.json
│   ├── Cargo.lock
│   ├── Cargo.toml
│   ├── gen
│   │   └── schemas
│   │       ├── acl-manifests.json
│   │       ├── capabilities.json
│   │       ├── desktop-schema.json
│   │       └── linux-schema.json
│   ├── icons
│   │   └── icon.png
│   ├── src
│   │   ├── backend.rs
│   │   ├── input_shape.rs
│   │   └── main.rs
│   └── tauri.conf.json
├── tests
│   ├── backend
│   │   ├── test_admin_logs.py
│   │   ├── test_agent_command.py
│   │   ├── test_agent_permission_reconcile.py
│   │   ├── test_agents_api.py
│   │   ├── test_agents_config.py
│   │   ├── test_agent_security.py
│   │   ├── test_attachments.py
│   │   ├── test_audio_call.py
│   │   ├── test_audio_capture.py
│   │   ├── test_audio_chat_contract.py
│   │   ├── test_audio_creation.py
│   │   ├── test_audio_dialog.py
│   │   ├── test_audio_text_chat.py
│   │   ├── test_authorization.py
│   │   ├── test_avalon_api_client.py
│   │   ├── test_avalon_client.py
│   │   ├── test_avalon_mcp_client.py
│   │   ├── test_companion_assets_contract.py
│   │   ├── test_companion_command.py
│   │   ├── test_companions_config.py
│   │   ├── test_chat_contract.py
│   │   ├── test_chat_embeddings.py
│   │   ├── test_chat_permission_reconcile.py
│   │   ├── test_chat_repository.py
│   │   ├── test_chats_contract.py
│   │   ├── test_chat_search.py
│   │   ├── test_chat_summary.py
│   │   ├── test_chat_service.py
│   │   ├── test_commands.py
│   │   ├── test_config.py
│   │   ├── test_confirmation_table.py
│   │   ├── test_context_compression.py
│   │   ├── test_context_compression_service.py
│   │   ├── test_conversation_migration.py
│   │   ├── test_file_copy.py
│   │   ├── test_health.py
│   │   ├── test_help_command.py
│   │   ├── test_llm_api.py
│   │   ├── test_llm_command.py
│   │   ├── test_mail.py
│   │   ├── test_main_startup.py
│   │   ├── test_mcp_client.py
│   │   ├── test_mcp_content.py
│   │   ├── test_mcp_memories.py
│   │   ├── test_mcp_music.py
│   │   ├── test_mcp_recall.py
│   │   ├── test_mcp_web.py
│   │   ├── test_mcp_workflow.py
│   │   ├── test_memories.py
│   │   ├── test_hybrid_search.py
│   │   ├── test_message_agent_migration.py
│   │   ├── test_models_config.py
│   │   ├── test_recall_memory.py
│   │   ├── test_recall_search.py
│   │   ├── test_semantic_foundation.py
│   │   ├── test_music_adapters.py
│   │   ├── test_music_repository.py
│   │   ├── test_music_service.py
│   │   ├── test_notification_hub.py
│   │   ├── test_ollama_runtime.py
│   │   ├── test_persistence.py
│   │   ├── test_portrait_assets_contract.py
│   │   ├── test_proactive_permissions.py
│   │   ├── test_runtime_blueprint.py
│   │   ├── test_scheduled_task_executor.py
│   │   ├── test_scheduled_task_repository.py
│   │   ├── test_scheduled_tasks.py
│   │   ├── test_secrets_config.py
│   │   ├── test_state.py
│   │   ├── test_tasks_api.py
│   │   ├── test_tavily_news_service.py
│   │   ├── test_tavily_web_service.py
│   │   ├── test_technical_messages.py
│   │   ├── test_think_mode.py
│   │   ├── test_think_mode_decision.py
│   │   ├── test_tool_runner.py
│   │   ├── test_tts_comparison_spike.py
│   │   ├── test_tts_contract.py
│   │   ├── test_faster_qwen3_container.py
│   │   ├── test_tts_factory.py
│   │   ├── test_tts_faster_qwen3.py
│   │   ├── test_tts_service.py
│   │   ├── test_ui_config_contract.py
│   │   ├── test_user_config.py
│   │   ├── test_user_settings.py
│   │   ├── test_web_content_history.py
│   │   ├── test_web_content_service.py
│   │   ├── test_web_history_mcp_integration.py
│   │   ├── test_web_read_history_repository.py
│   │   ├── test_web_search_service.py
│   │   ├── test_whisper_stt.py
│   │   ├── test_workflow_confirmations.py
│   │   ├── test_workflow_execution_manager.py
│   │   ├── test_workflow_execution_repository.py
│   │   ├── test_workflow_runtime_contract.py
│   │   ├── test_workflows_config.py
│   │   ├── test_workflow_sdk.py
│   │   └── test_workflow_service.py
│   ├── data
│   │   ├── german-transcription.wav
│   │   ├── long-text.txt
│   │   └── long-text.wav
│   ├── e2e
│   │   └── companion-thinking.spec.ts
│   ├── frontend
│   │   ├── agents.spec.ts
│   │   ├── App.spec.ts
│   │   ├── audioCallBinding.spec.ts
│   │   ├── backend.dialog.spec.ts
│   │   ├── backend.spec.ts
│   │   ├── chatExport.spec.ts
│   │   ├── ChatWindow.spec.ts
│   │   ├── ConfirmationGrid.spec.ts
│   │   ├── eventBroker.spec.ts
│   │   ├── externalLinks.spec.ts
│   │   ├── ManagementWindow.spec.ts
│   │   ├── MarkdownComposer.spec.ts
│   │   ├── MarkdownMessage.spec.ts
│   │   ├── messageTime.spec.ts
│   │   ├── runtimeWarmup.spec.ts
│   │   ├── tasks_view.spec.ts
│   │   ├── uiConfig.spec.ts
│   │   ├── useTransientChat.dialog.spec.ts
│   │   ├── useTransientChat.spec.ts
│   │   └── WorkflowDecorator.spec.ts
│   └── integration
│       ├── hitl_tests.py
│       ├── test_api_documentation.py
│       ├── test_audio_capture_integration.py
│       ├── test_ddgs_web_search_integration.py
│       ├── test_hitl_chat_search.py
│       ├── test_hitl_client.py
│       ├── test_hitl_llm_switch.py
│       ├── test_hitl_mcp_content.py
│       ├── test_hitl_memories.py
│       ├── test_hitl_token_smoke.py
│       ├── test_mcp_mail.py
│       ├── test_mcp_ollama_tool_calling_spike.py
│       ├── test_music_mcp.py
│       ├── test_ollama_audio_input_streaming_spike.py
│       ├── test_ollama_integration.py
│       ├── test_ollama_tool_calling_integration.py
│       ├── test_serena_mcp.py
│       ├── test_tavily_news_integration.py
│       └── test_text_chat_blueprint.py
└── uv.lock

87 directories, 525 files
```

## System

- **Ziel:** lokaler Desktop-Companion mit Text-Chat, lokalem Speech-to-Text und lokalem TTS.
- **Desktop:** Tauri; transparente companion-Shell plus normale Chat-Window; Vue in Tauri-Webviews, Python-Backend als eigener, von Tauri gestarteter/überwachter/beendeter Prozess.
- **Frontend:** Vue 3, TypeScript, Vite in `frontend`; Roots: companion `frontend/src/App.vue`, Chat `frontend/src/ChatWindow.vue`; HTTP zum Backend.
- **Backend:** Python, FastAPI, MCP Python SDK v2 in `backend/app`; API, MCP, Application, SQLite-Persistenz, Runtime-Adapter, Audio, TTS, Konfiguration.
- **Transport:** loopback-only `192.168.178.60:8095`, JSON, request-scoped SSE für Chat/Audio und ein zentraler langlebiger Notification-SSE `GET /api/v1/events`; API `/api/v1`, MCP `/mcp`. Der companion hält die einzige langlebige Frontend-EventSource und verteilt Notifications über Tauri Events an die Webviews. Fachliche API- und MCP-Requests tragen einen lokalen, unsigned Bearer-Token des jeweils wirksamen Agents zur Identifikation; `/health`, UI-Bootstrap einschließlich agent-spezifischer Token-Ausgabe, globale Invalidation-SSE sowie direkt geladene companion-/Attachment-Ressourcen sind explizit tokenfrei.
- **MCP-Fähigkeiten:** `music.play_tracks`, `web.serp_search`, `web.httpx_fetch`, `tavily.search`, `tavily.extract`, `workflow.execute`, `content.create-audio`, `file.copy`, `mail.set_provider`, `mail.get_provider_stats`, `mail.get_messages`, `mail.get_messages_by_thread`, `mail.get_mail`, `mail.get_attachment`, `mail.get_categories`, `mail.create_categories`, `mail.set_categories`, `mail.set_categories_batch`, `mail.unset_categories`.
- **Authorization:** Agents sind die Authorization-Subjects; `permission_sets` begrenzen ihre möglichen Rechte, konkrete Grants werden persistent gespeichert. Capability-Aufrufe laufen über `PermissionGuard`; fehlende Grants können einen Human-in-the-loop-Request erzeugen, ohne Authorization-Details dem LLM offenzulegen.

### Desktop- und Fensterverhalten

- `main`: companion, always-on-top, transparent, ohne Dekoration; Schließen beendet die App.
- `chat`: initial verborgen, resizable, mit Dekoration; Schließen versteckt Webview-State nur. Nativer Fenstertitel ist bei transientem Chat `New Chat - Avalon` und folgt bei persistierten Chats dem selektierten Chat-Titel (`<title> - Avalon`).
- `management`: generisches Management-Window mit Tabs `Permissions`, `Confirmations`, `Logs` und `Tasks`. Permission-Ansicht unterstützt reaktive Authorization-Requests und proaktive Grant-Verwaltung; Workflow-Confirmations erlauben tabellarische Human-in-the-loop-Prüfung mit Edit/Validierung sowie Approve/Reject je Row. Beide verwenden das Avalon-eigene generische AG-Grid-Modell. Pending-State wird über den zentralen SSE-Broker und Tauri Events invalidiert und im bestehenden companion-Pending-Ballon aggregiert.

- companion-Doppelklick zeigt/fokussiert vorhandenes Chatfenster. Geometrie-Persistenz nicht implementiert.
- Chat-Laufzeitstatus geht über Tauri-Events an companion-Webview.
- X11: native SHAPE-Inputregionen aus PNG-Alpha; beide Fenster erhalten das Avalon-Icon. Cinnamon/X11-Identität über Desktop-Entry mit `StartupWMClass=Avalon`.

## Gespräche und Kontext

- SQLite `~/.avalon/avalon.sqlite`, Alembic, SSE-Antworten.
- Start immer mit transientem New Chat; Persistenz beim ersten Senden. Persistierte Chats listen/öffnen vollständige Historie. `Message` ist die gemeinsame chronologische Basis für `TextMessage` und `ProgressMessage` mit optionaler agent_id; Assistant- und Progress-Messages binden sich an den zum Erstellungszeitpunkt im Chat aktiven Agenten, während User-Nachrichten `agent_id=NULL` tragen. Progress-Updates verändern die ursprüngliche Position der Message nicht.
- Aktiver Kontext: Persona/Instructions des dem Chat zugeordneten Agenten + komprimierte Historie + Textnachrichten nach `compressed_through_seq`; `ProgressMessage` wird nicht in den LLM-/Kompressionskontext übernommen. Audio mit persistierter `chat_id` rekonstruiert denselben Kontext serverseitig.
- Nach vollständigen Text- und Audioturns best-effort asynchrone Komprimierung. Terminales `chat_context_compression_failed` blockiert Text/Audioturns mit HTTP 409.
- Aktueller Zeitpunkt/Lokation sowie Persona/Instructions des dem Chat zugeordneten Agenten werden als Systemkontext für Assistenten-Text verwendet, nie für STT oder automatische Titel.
- Assistant-Text nur komplett erfolgreich persistieren; Abbruch/Fehler-Teilausgabe nie. Auto-Titel: Retry nach vollständigen Text-/Audioturns (außer aktiven Audio-Calls; dort nach Call-Ende), solange `chat.title` dem `DEFAULT_TITLE_PATTERN` entspricht (Alembic `0029` entfernt `title_is_manual`/`auto_title_attempted`); Basis sind die ersten 4 Textnachrichten.
- Chats: Pin, Umbenennen, physisch löschen, Markdown exportieren. Reihenfolge im Backend nach Aktivität; UI separiert angeheftete Chats. Löschen des sichtbaren Chats => leeres New Chat.
- Attachments sind unabhängige, unveränderliche File-Artefakte in `~/.avalon/attachments/`; die n:m-Relation zu Messages hat keine weiteren Fachfelder. Sie werden per Copy-in einzeln für bestehende Messages erstellt, beim Löschen einer Message nicht entfernt und niemals automatisch in LLM-Kontext übernommen.
- Audio-UI: Placeholder `🎤 Sprachnachricht` bleibt transient; erst das vollständige STT-Ergebnis wird normale persistierte User-Nachricht und Kontext. STT-Fehler/Timeout/leeres Ergebnis starten kein LLM und hinterlassen keine partielle User-Nachricht. Assistant-Generierung startet danach über den normalen Text-LLM-Pfad.
- Mehrere persistierte Chats können parallele Textstreams haben; Stop betrifft nur den sichtbaren laufenden Chat.
- Jeder persistierte Chat besitzt einen Agenten (`agent_id`, NOT NULL). `/agent invite <key|name-prefix>` wechselt auf einen konfigurierten Agenten. Der aktive Agent bestimmt Persona/Instructions und ist zugleich das Authorization-Subject des Chats; Kontextkompression verwendet dieselbe Identität. Agent-Keys sind case-insensitiv eindeutig; `name` und `icon` sind persistierte, veränderliche Anzeige-Metadaten und werden beim Startup aus `agents.yaml` reconciliert. Chat-Summaries liefern sie auch für nicht mehr konfigurierte Agents als `agent_name` und `agent_icon`. Die Chatliste stellt bei nichtleerem Icon `<icon> <title>`, sonst nur den Titel dar; der Tooltip zeigt weiterhin den Agent-Namen.

## Kernflüsse

### Backendstart und Health

- Entry `backend/app/main.py:create_app`: Logging konfigurieren, User-Konfiguration laden/validieren, dann Alembic bis Head; Fehler lassen Start fehlschlagen und werden über Python-Logging protokolliert. CORS für Browser `GET, POST, PATCH, DELETE`; Router installieren.
- `GET /health` → `backend/app/api/routes/health.py:health`, Schema `HealthResponse`; nur HTTP-Readiness.

### Text-Chat

- `POST /api/v1/chat` → `routes/chat.py:create_chat_response` → `ChatService` → `ModelRuntime.generate_text_stream`.
- Request `{"message":"<prompt>"}` oder `{"chat_id":<id>,"message":"<prompt>"}`; unbekannte Chat-ID vor `StreamingResponse` mit 404 ablehnen.
- SSE: `chat {"id":"<chat-id>"}`, `chunk {"text":"<chunk>"}`, `done {}`, `error {}`. Reihenfolge: `chat`, 0+ `chunk`, `done`; `done` vor optionaler Titel-Finalisierung, EOF erst danach. Laufzeitfehler: `error`, kein `done`; technische Details nicht öffentlich. Cancellation propagiert ohne `error`.

### Authorization und Tool-Calls

- Neue Chats verwenden den in `config.yaml` konfigurierten Default-Agent; dessen Agent-Definition und Permissions stammen aus `agents.yaml` und werden beim App-Start transactional reconciliiert. Der Chat-Agent ist der effektive Permission-Träger.
- `ToolRunner` ist capability-agnostisch: agent-spezifische Tooldefinitionen werden über MCP `tools/list` bezogen und statisch gecacht. Das Modell erhält pro Turn eine Übersicht aus Namen und Beschreibungen und lädt vollständige Definitionen bei Bedarf über `load_tool_definitions` nach; geladene Definitionen gelten bis zum Ende des Turns. Der Tool-Loop erlaubt bis zu zehn Modellaufrufe. MCP-Tool-Calls werden generisch über `tools/call` ausgeführt; identische Calls werden innerhalb eines Tool-Loops über stabile Call-Keys nur einmal ausgeführt und das Ergebnis wiederverwendet.
- MCP bildet die Authorization-Grenze. Toolnamen `<context>.<key>` werden über `(context, key)` dynamisch gegen `permission_catalog` aufgelöst. `tools/list` exponiert nur Tools mit passendem `permission_set`; Grants beeinflussen Discovery nicht. `tools/call` verwendet dieselbe Permission-Auflösung und führt den Call über `PermissionGuard` aus.
- `PermissionGuard`: aufgelöstes `permission_set` → vorhandenen Grant für den gesamten Call prüfen → sonst Authorization-Request erzeugen und Capability-Call bis Entscheidung suspendieren. Konkrete Permission-Implementierung interpretiert Scope/Items und formatiert Items für die UI.
- Grant-Typen: `permanent`, `duration`, `range`; `range` speichert konkrete freigegebene Items und ist zeitlich begrenzt. UI darf die Items des aktuellen Calls einschränken, nie erweitern; Confirm mit leerer Auswahl ist erfolgreicher Call mit leerer Itemliste.
- Grants können zusätzlich proaktiv über den `Permissions`-Tab des Confirmation-Windows eines Chats verwaltet werden. Maßgeblich ist der effektive Agent des Chats. Permissions sind als Rows selektierbar; `Approve` und `Revoke` wirken gesammelt auf die Selektion. `duration` verwendet beim Approve die gemeinsame Expiry, `permanent` ignoriert sie und zeigt keine Expiry; Revoke ohne vorhandenen Grant ist ein No-op. Abgelaufene Duration-Grants gelten als nicht vorhanden. Neue Duration-Grants verwenden `default_expiry` des `permission_set` zur Initialisierung der konkreten Ablaufzeit. `range` kann ohne Capability-Request nicht proaktiv erzeugt werden; bestehende aktive Range-Grants werden nur read-only angezeigt.

- Kein `permission_set` → `PermissionDenied` ohne Dialog. Benutzer-Abbruch → `AbortException`; Timeout → `AuthorizationTimeout`. Abort beendet die aktuelle Agent-/Tool-Operation.
- `GET /api/v1/authorization-requests` liefert die globale Pending-Inbox; Confirm/Abort entscheiden Requests. `GET /api/v1/events` bündelt Invalidierungen der Authorization-Requests, Workflow-Confirmations und Workflow-Executions. Nur der companion hält diese SSE-Verbindung dauerhaft, verteilt die drei unveränderten Eventtypen über Tauri an die Webviews und invalidiert alle Bereiche beim Start sowie nach Reconnect. Confirmation-Window lädt initial und nach Tauri-Event; bei noch nicht sichtbarem Request pollt es höchstens 5 s in 500-ms-Abständen und stoppt sobald ein Request sichtbar ist.
- Das Confirmation-Window unterstützt zwei Permission-Modi: reaktiv für offene Authorization-Requests unter dem Default-/UI-Agent und proaktiv für die Grants eines konkreten Chats unter dessen effektivem Agent. Das Chat-Kontextmenü öffnet den proaktiven Modus über `Permissions`; der separate Confirmation-Webview initialisiert den für seinen Modus erforderlichen Bearer selbst. Das generische Confirmation-Grid-Modell ist vom AG-Grid-Renderer getrennt; AG-Grid-Typen bleiben Frontend-Implementierungsdetail.
- Workflow-Confirmations sind eine Workflow-Runtime-Funktion, keine MCP-Capability und kein Permission-Grant. Ein Workflow übergibt Schema und Rows und blockiert bis Confirm oder Cancel; die Execution bleibt dabei `running`. Der prozesslokale Confirmation-Manager ergänzt jede Row um `avalon_confirmation=unconfirmed`; Confirm liefert die vollständigen, ggf. editierten Rows mit `approved|rejected` zurück, Cancel wird als eigener Fehler an den Workflow gemeldet. Kein Timeout, keine Persistenz/Recovery und keine Queue für mehrere Confirmations. Die lokale Human-UI darf Confirmations agentübergreifend lesen/entscheiden, benötigt aber weiterhin einen gültigen Avalon-Agent-Bearer; Runtime-Aufrufe des Workflows bleiben an Parent-Agent und Execution gebunden.


### Audio

- Capture Python-Backend via `PipeWireRecorder`/`pw-record`; PTT und Dialog teilen Recorder und laufen nicht parallel. Kein hartes Aufnahmelimit.
- PTT: Chatfenster gedrückt → `POST /audio/recording/start` → release `POST /audio/recording/stop` mit Client-Kontext/optional `chat_id`; Capture startet sofort, Whisper-Warm-up parallel.
- Dialog: companion Call besitzt den kontinuierlichen Modus; Chat Call delegiert mit selektierter `chat_id`. `POST /audio/dialog/turn`; wartet vor Sprache unbegrenzt, RMS startet den Turn, konfigurierter Stillezeitraum beendet ihn.
- STT ist unabhängig vom `ModelRuntime`: `faster-whisper` `small`, CPU-only/int8, fest `de`, `beam_size=5`. PCM wird während Capture in 10-s-Fenstern mit 2-s-Overlap/8-s-Step transkribiert; nur ein Whisper-Inference gleichzeitig. Finaler Tail nur für noch nicht vollständig abgedecktes Audio; Transkripte deterministisch über exakten normalisierten Wort-Overlap zusammenführen.
- Nach Recording-Ende dürfen ausstehende STT-Arbeiten maximal 30 s den Turn aufhalten. STT-Fehler, Timeout oder leeres Endtranskript beenden den Turn ohne LLM-Aufruf. Bereits laufende blockierende Whisper-Inference darf im Worker auslaufen und hält bis dahin Single-Flight, ohne den fehlgeschlagenen Turn weiter zu blockieren.
- Erfolgsfluss: Capture → STT → User-Message persistieren → `ModelRuntime.generate_text_stream`. Parallel: `DialogTextSegments` (Satz-/Zeilenumbruch + Rest) → `DialogSpeech` (serielle `POST /api/v1/tts/streaming`) → `StreamingAudio` (Web Audio, 80 ms Startpuffer). `playback_id`-Freigabe via `notifyTtsPlaybackEnded`. `onWaiting` steuert companion-Denk-/Sprechzustand. `stop()` bricht TTS/Playback ab (LLM läuft weiter); `discardPending()` verwirft ungestartete Abschnitte bei Textstream-Fehler. Kein Audio an LLM-Adapter.
- Whisper lazy-load; Idle-Unload nach 10 min ohne STT-Nutzung, solange kein Audio-Call aktiv ist. Aktiver Audio-Call hält Whisper resident. Call-Readiness verlangt LLM- und Whisper-Warm-up; erst danach `greeting_audio`.
- companion-Call ohne Chat bindet beim ersten erfolgreichen Sprachturn einen Chat; Bindung bleibt bis Call-Ende. Nach Read-Aloud startet Listener erneut, Ende nur explizit am companion.
- Während Modell/TTS keine Audio-Barge-in. Stop von Antwort-Audio bricht Modell nicht ab; Stop vor TTS überspringt TTS. Call-State umfasst Aufnahme, Modellverarbeitung und Playback als aktiven Turn; Textantworten im gebundenen Call-Chat werden für companion-TTS eingereiht.
- Capture-Vorgaben: `audio_wait_exceed_seconds` (Standard 0,7 s), RMS `0.008`, 16 kHz mono S16. MediaRecorder wurde nach WebKitGTK-Nullchunks verworfen.

### TTS

- Contract `backend/app/tts/base.py:TextToSpeech`; Factory `create_tts_engine`; Lifecycle `TtsService`.
- `deploy/faster_qwen3_tts/`: CUDA-Container mit `faster-qwen3-tts` und lokal eingebundenem Qwen3-TTS-1.7B-Base-Modell; beim Start werden alle Voice-Clone-Prompts vorbereitet. `GET /health` meldet Bereitschaft; `POST /synthesize_streaming` liefert längenpräfixierte WAV-Chunks.
- `deploy/build_faster_qwen3_tts_container.sh`: baut und startet den Container mit `tts.faster_qwen3_tts` aus der YAML-Konfiguration, prüft Bereitschaft und die Synthese von „Hallo“ und stoppt ihn anschließend.
- Endpoints: `POST /api/v1/tts`, `POST /api/v1/tts/streaming`, `POST /api/v1/tts/playback-ended`; vollständiges WAV oder längenpräfixierte WAV-Chunks, eine Synthese gleichzeitig, keine Queue. Vorlesen verwendet die konfigurierte Stimme des Nachrichtenagenten; Agentenstimmen werden beim Start gegen das Voice-Mapping geprüft. Playback-ID steuert den Idle-Lifecycle; Entladen stoppt den Container.
- Der Qwen-Adapter entfernt Emojis, zerlegt Text in Abschnitte bis 2000 Zeichen und fügt die WAV-Ergebnisse zusammen. Bei einem fehlgeschlagenen Syntheseaufruf startet er den Container neu und wiederholt den betreffenden Abschnitt einmal.
- Das Frontend wandelt fertiges Markdown in Plaintext. Alle bestehenden Voice-Keys verwenden Qwen; `default`, `fast` und `podcast` verwenden Josie.

### MCP-Fähigkeiten

- MCP Streamable HTTP `/mcp` ist die einheitliche Capability-Grenze; Discovery und Aufruf erfolgen über `tools/list` bzw. `tools/call`. Toolnamen folgen in der Regel `<context>.<key>` und werden über `permission_catalog` an das Permission-System gebunden; `recall_memory` ist explizit `memories.recall` zugeordnet.
- `recall_memory` (`backend/mcp/recall_memory.py`) sucht für den Agenten des aufrufenden Chats, liefert zeitlich eingeordnete Treffer und eine Leitplanke und persistiert den Tool-Payload nicht. Ein passendes `memories.recall`-Permission-Set ist für die Discovery erforderlich.
- `music.play_tracks` (`backend/app/mcp/music.py:register_music_tools`) ist als MCP-Capability registriert; Sichtbarkeit für einen Agent entsteht erst durch ein entsprechendes `permission_set`.
- `track_ids: list[int]` wird vollständig geloggt; `MusicService` löst `tracks.id → file_path` aus externer Musik-SQLite auf. Reihenfolge/Duplikate erhalten, unbekannte IDs auslassen; Playlist `/tmp/avalon_music.m3u`, Celluloid starten.
- `web.serp_search(keywords, mode, timelimit, unseen, max_results=5, region="us-en")` (`backend/mcp/web.py:register_web_tools`) delegiert an `WebSearchService`; vollständige Suchbegriffe vor Ausführung loggen. Erfolgreiche Suchergebnisse werden durch den Tool Runner als technische Nachrichten persistiert.
- `WebSearchService` nutzt `ddgs`/DuckDuckGo außerhalb des asyncio-Event-Loops: Region `de-de`, SafeSearch off, max. 5 Treffer, 10-s Timeout, keine Retries. Ergebnis `title`, `url`, `snippet`; keine Treffer `[]`, Provider-/Formatfehler propagieren.
- `web.httpx_fetch(url)` lädt HTTP/HTTPS-Inhalte mit Redirect-Validierung, 10-s Timeout und ohne Retries. Nur finale 2xx-Antworten mit `text/html` oder `text/plain`; HTML wird als LLM-tauglicher Hauptinhalt extrahiert. Ergebnis `url`, `content`, `truncated`; Content maximal 20.000 Zeichen. Private/Loopback-/Link-local-Ziele sind erlaubt.
- `tavily.search(query, topic, time_range, max_results, country, include_domains, exclude_domains)` verwendet Tavily Search und gibt `title`, `url`, `snippet`, `published_date` und `score` zurück. Erfolgreiche Ergebnisse persistiert der Tool Runner wie bei `web.serp_search`.
- `tavily.extract(urls, query=None)` verwendet Tavily Extract mit `format="markdown"`; bei Query werden bis zu drei Ausschnitte je URL abgerufen. Fehlgeschlagene oder fehlende Extraktionen lassen den gesamten Aufruf fehlschlagen.
- Alle vier Web-Capabilities verwenden die Permission `web.search` ohne Domain-Scope und sind unter `mcp.web` verfügbar. Der Freigabedialog zeigt Capability und übergebene Parameter; `range`-Freigaben vergleichen beides. Die News-Capabilities liegen unter `mcp.news`.
- Die News-Capabilities verwenden die gemeinsame Berechtigung `context=news`, `key=search`. `mcp/server.py` ordnet beide Toolnamen diesem Permission-Catalog-Eintrag zu. Die vollständigen Eingabeparameter werden protokolliert; Tavily-Fehler werden nicht in leere Ergebnisse umgewandelt.
- `workflow.execute(workflow_key, payload)` (`backend/app/mcp/workflow.py`) startet ausschließlich registrierte Workflows. `workflows.yaml` wird beim Backendstart geladen/validiert und löst den logischen Workflow-Key serverseitig auf einen Python-Dateipfad auf. Der interne MCP-Client transportiert `chat_id` und eine pro LLM-/Tool-Cycle erzeugte `invocation_id` serverseitig über Request-`_meta`; diese Runtime-Metadaten sind keine LLM-generierten Tool-Argumente. `WorkflowService` verlangt den effektiven Agent des aufrufenden Chats, prüft dessen Chat-Zuordnung, erzeugt für die Invocation eine chronologisch positionierte `ProgressMessage` und eine persistierte `WorkflowExecution`, startet den Workflow out-of-process mit `sys.executable` und übergibt per stdin einen JSON-Envelope aus Avalon-Runtime-Kontext und workflow-spezifischem Payload. Der `avalon`-Header enthält `workflow_execution_id`, Backend-URL und den Key des Parent-Agents sowie einen Snapshot des Modellkontexts zum Startzeitpunkt: den aktiven Gesprächskontext unter Berücksichtigung von `compressed_context`/`compressed_through_seq` sowie aktuellen Europe/Berlin-Zeit- und München-Ortskontext. Der Workflow besitzt keine eigene Authorization-Identität und löst über den Parent-Agent-Key einen Token für seine Avalon-HTTP-Aufrufe auf; Persona und Instructions lädt der Workflow-Client bei Bedarf über die Agents-API und hält sie für die Laufzeit vor; der fachliche `payload` bleibt davon getrennt und unverändert.
- `WorkflowExecution` ist die autoritative Lifecycle-Entität mit `running|pending|completed|failed|aborted`; terminale Executions sind unveränderlich. Exit 0 setzt eine noch nicht terminale Execution auf `completed`, Non-zero Exit auf `failed` und ergänzt sichtbaren technischen Progress; ein Prozess-Startfehler wird ebenfalls als `failed` mit verständlicher Progress-Meldung persistiert. Runtime-Updates werden über den Bearer-Agent identifiziert und nur akzeptiert, wenn die Execution zu einem Chat dieses Agents gehört; ein separater execution-spezifischer Runtime-Token existiert nicht mehr.
- Workflow-Progress wird über die Runtime-API persistent als vollständiger Message-Stack der zugehörigen `ProgressMessage` aktualisiert. Tatsächliche Änderungen erzeugen eine `workflow_execution`-Notification über den zentralen SSE-Hub und Tauri Events; identische Updates sind idempotent und erzeugen kein Event. Eine laufende, dem Bearer-Agent zugeordnete Execution kann außerdem über `POST /workflow-executions/{execution_id}/agent-message` eine reguläre Assistant-Textnachricht im zugehörigen Chat persistieren; die vorhandene Chat-Persistenz löst dabei die bestehende `chats_changed`-Invalidierung aus. Das Frontend lädt nach Invalidation den persistenten Chat neu; die DB bleibt die autoritative Wahrheit.
- `workflow.execute` ist kein generischer Python-Executor: `WorkflowExecutePermission` verlangt exakt einen Workflow-Key und dessen explizite Aufnahme in den `permission_set.scope`; leere Items, leerer/nicht passender Scope oder unbekannte Workflow-Keys erlauben keinen Prozessstart.
- `content.create-audio(content, output_file)` erzeugt über die konfigurierte TTS-Engine eine MP3-Datei. `output_file` muss `.mp3` sein; Parent-Verzeichnisse werden angelegt, bestehende Ziele ersetzt. Die Capability erzeugt zunächst WAV und konvertiert per `ffmpeg` über eine temporäre MP3; das finale Ziel wird erst nach erfolgreicher Konvertierung ersetzt. `ContentCreateAudioPermission` begrenzt Zielpfade über `permission_set.scope`.
- `file.copy(source, destination)` (`backend/app/mcp/file.py`) kopiert reguläre Dateien, Symlinks oder Verzeichnisbäume mit Merge-/Overwrite-Semantik; Dateien verwenden `copy2`, fehlende Ziel-Unterverzeichnisse werden angelegt. `FileCopyPermission` autorisiert gepaarte Source-/Destination-Verzeichnis-Roots aus `permission_set.scope`; der ausgewählte `FileCopyScope` wird explizit an `FileCopyService` übergeben. Pfade mit `..`, Scope-Escapes, Special Files sowie Source-/Destination-/kopierte Symlink-Escapes werden abgewiesen. Verzeichnis-Copies validieren den vollständigen Baum vor dem ersten Write; unerwartete I/O-Fehler haben bewusst keinen Rollback.
- `mail.*` ist der erste providerneutrale, nur lesende Mail-Durchstich. Alle vier MCP-Tools sind über den gemeinsamen Katalogeintrag `mail.read` autorisiert. `MailProviderManager` hält die Prozessauswahl in `AvalonState.active_mail_provider` und trennt beim erfolgreichen Wechsel den bisherigen Provider. AP1 implementiert Gmail via IMAP/XOAUTH2, 500-ms-Command-Throttling, `INBOX`-Metadaten und Thread-Abfragen über `X-GM-THRID`; naive Zeitfilter werden als lokale Systemzeit interpretiert, nach UTC normalisiert und ein fehlendes `before` begrenzt auf die lokale Aufrufzeit. OAuth-Konfiguration liegt unter `mail.google`; Gmail „Alle Nachrichten“ wird über das `\\All`-Special-Use-Flag statt lokalisierter Ordnernamen ermittelt.

## Module

### Backend: Komposition, API und Konfiguration


- `backend/app/config.py`: eingefrorene `LlmConfig(key, model)`, `Settings`-Singleton. Relevante Felder: Netz/DB/CORS/Sprache, Audio-Silence, Kontextkompressions-Parameter, Ollama, `llm_models`, TTS-Engine/Device/Revision/Idle sowie Logging. `configure_logging()` konfiguriert Root-Logging auf INFO mit Logdatei und stderr-Stream. Für Start, Health, Runtime, Audio, TTS.
- `backend/app/secrets_config.py`: lädt einmalig `~/.avalon/security/secrets.json`, validiert `tavily.api-key` und stellt Secrets ausschließlich prozesslokal bereit; Fehler stoppen den Backend-Start ohne Secret-Werte zu protokollieren.
- `backend/app/state.py`: prozesslokaler companion, aktives LLM, Inferenzzähler, Switch-Guard; Standard-LLM beim Start, nicht persistent; Modellwechsel während Inferenz blockieren.
- `backend/app/commands`: async Commands mit registrierten, whitespace-normalisierten Keys variabler Länge; Registry löst Invocations case-insensitiv per längstem passenden Key auf Token-Grenzen auf, Rest bleibt Payload. Aktuell `/companion set <key>`, `/llm set <key>`, `/agent invite <key-or-name-prefix>`, `/help [command-prefix]`. Commands liefern über `get_help()` ihre eigene Usage/Beschreibung/Optionen und dynamischen verfügbaren Werte; `HelpCommand` aggregiert diese Registry-basiert, ohne Command-Wissen zu duplizieren, und filtert exakt bzw. nach vollständigem Key-Prefix. Agent-Invite löst zuerst exakte Keys, dann eindeutige Namenspräfixe auf und wechselt den aktiv zugeordneten Agenten direkt. Invite wechselt die persistierte Chat/Agent-Autorisierungsidentität; der bestehende Chatverlauf bleibt erhalten. LLM: unbekannt/nicht verfügbar ablehnen, gleiches Modell No-op, altes unloaden, Ziel aufwärmen, erst dann publizieren; bei Warm-up-Fehler altes wiederherstellen, bei Fehlschlag terminieren.
- `backend/app/main.py`: `create_app() -> FastAPI`, `StderrExceptionMiddleware`, Agent-ASGI-Grenze, `app`; validiert Konfiguration, initialisiert State und AgentsConfig, verlangt Standard-LLM in Ollama, warnt bei anderen, Alembic + MCP-Session-Lifespan, mountet `/mcp`. Fachliche API-/MCP-Requests lösen den lokalen unsigned Bearer-Token zentral zur `agent_id` auf; API-Requests erhalten sie im ASGI-Scope, MCP über request-lokalen Agent-Kontext; alle Pfade unter `/api/v1/assets/` sind tokenfrei.
- `backend/app/mcp/security.py`: gemeinsames lokales Bearer-Tokenformat zur Agent-Identifikation; erzeugt Tokens aus `agent_id` und löst sie wieder auf. Der Token ist innerhalb Avalons Local-Only/Linux-User-Security-Grenze ein Identitätstransport, kein externes Security-Credential; keine Signatur oder Expiry.
- `backend/app/api/router.py`: Health root; UI, Assets, Runtime, Chat, Chatmanagement, Authorization, zentraler Notification-SSE, Audio/Call, TTS unter `/api/v1`.
- `backend/app/authorization`: `PermissionGuard`, konkrete Permission-Checks/Formatter, Authorization-Request-Manager, Typen/Exceptions und Runtime-Wiring.
- `backend/app/persistence/authorization_repository.py`: Agent-Permission-Sets, Permission-Katalog und Grants; historische Authorization-Migrationen beginnen mit `0005_add_authorization_schema.py`, der Principal→Agent-Schemarefactor erfolgt in einer späteren Migration.
- Agent-Definitionen und Permissions aus `agents.yaml` werden beim App-Start validiert und transactional in die Authorization-DB reconciliiert. Fehlende Agents und Permission-Catalog-Einträge werden angelegt; persistierte Agent-Metadaten `name` und `icon` werden aus der Konfiguration aktualisiert. Nicht mehr konfigurierte Agents bleiben mit ihren zuletzt persistierten Metadaten für bestehende Chats erhalten. Permission-Sets werden angelegt, aktualisiert, reaktiviert oder via `is_active=false` deaktiviert. `scope` bleibt semantisch opaque und wird als kanonisches JSON persistiert. Der Reconcile ist atomar und idempotent; die jeweilige Agent-Konfiguration ist für dessen Permission-Sets führend.
- `backend/app/services/tool_runner.py`: capability-agnostischer LLM-Tool-Loop; bezieht agent-spezifische Tooldefinitionen über MCP, cached sie statisch und dispatcht Tool-Calls generisch über MCP. Der interne MCP-Client ergänzt serverseitigen Invocation-Kontext (`chat_id`, `invocation_id`) als Request-`_meta`, ohne ihn dem LLM als Tool-Argument zu exponieren. Turn-lokaler Result-Cache verhindert wiederholte Ausführung identischer Tool-Calls.
- `backend/app/api/routes/authorization.py`: Pending-Requests und Confirm/Abort für die globale Permission-Inbox.
- `backend/app/api/routes/events.py`, `backend/app/services/notification_hub.py`, `backend/app/services/chat_events.py`, `services/audio_call.py`: zentraler tokenfreier Notification-SSE `GET /api/v1/events`; aggregiert Authorization-Requests, Workflow-Confirmations, Workflow-Executions, Chat-Persistenz- und Audio-Call-Statusänderungen aus prozesslokalen Event-Managern. Audio-Call-Invalidierungen werden nur bei Änderungen von `active`, `chat_id`, `turn_active` oder `pending_speech` veröffentlicht. Eventtypen `authorization_requests_changed`, `workflow_confirmations_changed`, `workflow_execution`, `chats_changed`, `audio_call_status_changed`; initiale Invalidierung aller Typen, Keepalive nach 15 s Inaktivität, Subscription-Cleanup bei Disconnect/Cancellation. Keine Event-Persistenz oder Replay.
- `backend/app/api/routes/runtime.py` — runtime control endpoints (warm-up).
- `backend/app/api/routes/llm.py` — global configured LLM selection and stateless inference: authenticated `GET`/`PUT /api/v1/llm` expose configured keys/current model (`GET` filters by `model.visible`) and delegate switches to the `/llm set` command operation; `POST /api/v1/llm/text` accepts caller-supplied `system`/`user`/`assistant` messages and returns non-streaming text without chat context, persistence, or tool calling.
- `backend/app/api/schemas.py`: öffentliche Verträge. `ChatRequest(chat_id?: positive int, message: non-empty)`, `ConversationMessage(role user|assistant, content)`, `AudioResponseRequest(messages, chat_id?)`, `HealthResponse`, Chat summary/detail (inkl. `agent_key`, `pinned`, `compression_error_code`, Message-Attachments), Rename (max. 200), Pin, TTS, Playback-ended, UI-Konfiguration/companion/Sprite-Regionen.
- `routes/health.py`: `health() -> HealthResponse`.
- `routes/runtime.py`: `POST /api/v1/runtime/warm-up`, stateless best-effort, Inhalt verwerfen.
- `routes/chat.py`: request-scoped ChatService mit Ollama/Persistenz und ToolRunner; `format_sse_event`, Chat-/Authorization-SSE und Fehlerabbildung; Cancellation unverändert.
- `routes/agents.py`: `GET /agents`, tokenfrei, liefert alle reconciliierten Agenten mit id, key, name, icon und portrait_url.
- `routes/chats.py`: `GET /chats`, `GET /chats/search` (hybride Suche, relevance/newest), `GET /chats/{id}`, `PATCH /chats/{id}`, `PATCH /chats/{id}/pinned`, `DELETE /chats/{id}`.
- `routes/attachments.py`: `POST /messages/{message_id}/attachments` (Multipart-Copy-in) und `GET /attachments/{id}/download`.
- `routes/audio.py`: Call status/start/end/turn-complete/speech-consume; recording start/abort/stop; dialog turn. Nutzt `AudioChatService`, `AudioCallState`, `ChatRepository`.
- `routes/tts.py`: Synthese und Playback-Lifecycle; `TtsService`, Factory.
- `routes/ui.py`: `GET /ui/config`, nur frontend-sichere effektive Standardcompanion-Daten; fertige absolute Asset-URLs mit Prozess-Cache-Token, keine Persona/Instruktionen/Pfade/TTS.
- `routes/assets.py`: Bilder `GET /assets/companion/images/{key}`, Greeting `GET /assets/companion/greeting`, Portraits `GET /assets/portraits/user` und `GET /assets/portraits/agents/{agent_key}`; case-insensitives Matching für Agent-Keys; fehlendes/unlesbares Portrait fällt mit Warning-Log auf `unknown_agent_portrait` zurück (HTTP 200); nur validierter effektiver companion für companion-Assets, keine Client-Pfade.
- `backend/app/user_config.py`: `~/.avalon/config.yaml` einmal laden, immutable; unbekannte Felder ablehnen. `hosting.host` und `hosting.port` sind Pflichtfelder und bestimmen die Backend-URL. Qwen-Host und -Port sowie das Pflichtfeld `ui.unknown_agent_portrait` werden validiert.
- `backend/app/user_settings.py`: veränderliche Benutzerpräferenzen aus `~/.avalon/user-settings.yaml`; fehlende Datei/Keys verwenden Defaults, syntaktisch oder semantisch ungültige vorhandene Werte lassen den Start fehlschlagen. `companion_zoom` ist ein Faktor von `0.5` bis `1.5`, Default `1.0`; optionales `user_portrait` fällt in-memory auf `unknown_agent_portrait` zurück; Laufzeitänderungen werden persistiert, externe Änderungen während des Prozesses nicht nachgeladen.
- `agents.yaml`, `backend/app/agents_config.py`: autoritative Agent-Konfiguration einschließlich Default-Agent, Pflichtfeld `portrait: Path` (Tilde-Expansion und Normalisierung), Persona/Instructions, optionalem Anzeige-`icon` und Permission-Catalog-Referenzen/-Sets; `icon` ist leer oder maximal ein Zeichen. Singleton-Lifecycle via `initialize_agents_config()` und `get_agents_config()`. Permission-Scopes dürfen strukturierte YAML-Werte enthalten und werden ohne Capability-spezifische Interpretation persistiert.

### Backend: Dienste und Persistenz

- `services/chat.py:ChatService`: `start_turn`, `stream_response`, `finalize_turn`; atomarer Chat+erste Usermessage, Commands, Kontextaufbau, Systemmessage, vollständige Assistant-Persistenz, einmaliger Auto-Titel. Abstrakt vom Runtime-Adapter; Langzeitgedächtnis fehlt.
- `services/context_compression.py`: `ContextCompressionService`, `CompressedContext`, `build_active_context`; modellabhängiger Trigger und Budgets anhand des zuletzt verwendeten Modells, char-basierte Schätzung, aktuelle Runden schützen, falls nötig einbeziehen, konkretes Outputbudget bei jedem Versuch neu berechnen, geringwertige Summaries bei Überschreiten der Akzeptanzgrenze deterministisch entfernen, versioniertes CAS, terminaler Fehler nur wenn Stars allein nicht passen.
- `persistence/chat_repository.py`: Modell und Think-Wert des letzten erfolgreichen Turns werden zusammen mit der Assistant-Antwort gespeichert; atomarer Erstturn, monoton steigende Nachrichten-`seq`, Aktivitätsliste, CRUD/Pin/Auto-Titel-Claim, atomarer Kompressionszustand per erwarteter Version und transaktionales Löschen eines Nachrichtensuffixes; FTS5-Chat-Suche mit chatweiter AND-Semantik, BM25-Titelgewichtung und Nachrichtenausschnitt; Textkontext liest ausschließlich `TextMessage`, während Chat-Details Text- und Progress-Messages chronologisch projizieren.
- Recall-Suchgrundlage: FTS5 für Titel/Summary und User-Agent-Tupel sowie semantische Chat- und Tupeltreffer; RRF führt die Rankings nach Agenten-, Chat- und Zeitraumfilter zusammen. `recall_memory` ist über `memories.recall` angebunden und benötigt den Runtime-Chat-Kontext.
- Semantische Suchgrundlage: SQLite-Tabellen für Chat-Dokumente und ihre Vektoren; die Embedding-Anbindung löst Modell und Ollama-Host über den konfigurierten Modell-Key auf und versieht Dokumente und Suchanfragen mit Nomic-Aufgabenpräfixen. Der System-Task „Chat Embeddings“ indexiert fehlende und geänderte Dokumente täglich inkrementell.
- `services/semantic_search.py`: Suchbegriffextraktion mit Ollama und RRF-Zusammenführung für die hybride User- und Recall-Suche.
- `services/recall_memory.py`: kombiniert Recall-Suchpfade per RRF mit Zeit-Boost und stellt begrenzte Trefferfenster mit Metadaten und Kontext zusammen.
- `persistence/models.py`: SQLAlchemy `Chat` (Titel, manuell, Pin, komprimierter Kontext, Seq/Version/Fehler); `Message` als gemeinsame chronologische Basis mit optionalem agent_id (ForeignKey agents.id, SET NULL) und konkreten `TextMessage`- und `ProgressMessage`-Daten; `WorkflowExecution` hält Workflow-Key und Lifecycle-State und ist mit seiner ProgressMessage verbunden; immutable `Attachment` und `MessageAttachment`. Ein separater Workflow-Runtime-Token wird nicht persistiert.
- `persistence/scheduled_task_repository.py`, `services/scheduled_tasks.py`, `services/scheduled_task_executor.py`: persistente Task-Konfigurationen mit zentraler, lokalzeitbasierter Berechnung des nächsten regulären Daily-, Weekly- oder Monthly-Termins sowie einer asynchronen FIFO-Execution-Engine. Prompt- und Workflow-Tasks verwenden den regulären Chat- beziehungsweise Workflow-Pfad, führen nicht-interaktive Permission-Prüfungen aus und markieren erzeugte Chat-Nachrichten mit der auslösenden Task.
- `services/chat_summary.py`, `persistence/chat_repository.py`: Der beim Start angelegte System-Task fasst täglich um 04:00 lokale Zeit dirty Chats sequenziell zusammen. Er verwendet das konfigurierte Default-Modell mit `think=false`, erzeugt deutsche Tags mit einem JSON-Schema und speichert das Ergebnis. `updated_at` schützt den Dirty-Status bei Änderungen während der Verarbeitung; Fehler einzelner Chats werden protokolliert, spätestens nach dem fünften Fehler endet der Lauf als fehlgeschlagen. System-Tasks sind über die API schreibgeschützt und manuell ausführbar.
- Workflow-Persistenz korreliert Progress über `(chat_id, invocation_id)`. Eine neue Invocation erzeugt eine neue `ProgressMessage`; deren Inhalt darf später aktualisiert werden, ohne ihre chronologische Position zu verändern. `WorkflowExecution` und `ProgressMessage` bleiben getrennte Verantwortlichkeiten: Execution = technische Lifecycle-Wahrheit, ProgressMessage = sichtbarer Conversation-Container.
- `persistence/tool_call_repository.py`, `services/tool_result_context.py`, `services/tool_summary.py`, `mcp/tool_results.py`, Alembic `0028`: Web-Tool-Ergebnisse (`tool_call_results`, `tool_search_hits`, `chat_tool_call_results`) + Dateien in `~/.avalon/storage/tool_calls` (`.md`, Original, `- summary.md`, `- lead.md`). `normalize_cache_url` entfernt Tracking-Params; `find_cached` nutzt 12 h TTL für `web.serp_search`/`tavily.search`. `associate()` bindet Ergebnis an `(chat_id, invocation_id, turn_seq)`. `build_tool_result_context()` rendert `<tool_call_results>` altersabhängig (`fetch`: ≤2 Turns Content begrenzt via `limit_characters`, sonst Lead; `serp_search`: ≤2 Turns Daten; `tavily.search`: Turn 0 Daten, sonst Lead). `ToolSummaryService` deferrt Chunk-Summaries (`MarkdownChunker`, JSON-Stringliste, 3 Versuche, Wort-/Zeichen-Fallback) + Lead (≤100 Wörter) über `InferenceTurn.defer()`. MCP `fetch_tool_call_result(id, offset_characters, max_characters)` liefert paginiertes `ToolCallResultPage`.
- `persistence/attachment_repository.py`, `services/attachments.py`: transaktionelles Persistieren/Verknüpfen und Copy-in-Storage mit UUID-Dateinamen, inhaltsbasierter MIME-Ermittlung via lokalem `file`-Tool (Fallback `application/octet-stream`) und 50-MB-Limit.
- `services/audio_text_chat.py:AudioTextChatService`: orchestriert PTT/Dialog als STT-first-Pipeline; Streaming-Chunks seriell transkribieren/mergen, finalen Usertext vor normalem Text-LLM persistieren, Post-Recording-STT-Timeout/Fehler/Empty behandeln, temporäre Audioartefakte bereinigen. PTT startet Capture vor parallelem Whisper-Warm-up.
- `services/audio_call.py:AudioCallState`: genau ein globaler Call, gebundene Chat-ID, `turn_active`, eine pending Assistant-Speech; Ende leert Assoziation/Pending. Relevante Statusänderungen invalidieren SSE-Abonnenten threadsicher.
- `services/tts.py`: `TtsBusyError`, `TtsResult(playback_id,audio)`, single-flight inkl. Cancellation, Playback-ID, Idle-Unload.
- `services/audio_creation.py`: `AudioCreationService` erzeugt über die bestehende TTS-Abstraktion WAV und konvertiert per externem `ffmpeg` zu MP3; temporäre Artefakte werden bei Erfolg und Fehler bereinigt, das Ziel erst nach erfolgreicher Konvertierung ersetzt.
- `services/file_copy.py`: `FileCopyService` führt `file.copy` mit explizitem `FileCopyScope` aus; vollständiger Security-Preflight vor Writes, rekursiver Directory-Merge, `copy2` für Dateien und Erhalt interner Symlinks. Scope-Escapes, `..`, Special Files und aus Source-/Destination-Roots herausführende Symlinks werden abgewiesen; unerwartete Schreibfehler werden ohne Compensation propagiert.
- `mcp/server.py`: MCP Streamable-HTTP-Komposition, Tool-Registrierung und zentrale Authorization-Grenze; agent-spezifische Discovery über `permission_catalog`/`permission_sets`, Capability-Aufrufe über dieselbe Permission-Auflösung und `PermissionGuard`. `mcp/music.py`: Musik-Grenze über `MusicService`; `mcp/web.py`: Web-Grenze über `WebSearchService`, `WebContentService`, `TavilyWebService` und `TavilyNewsService`, einschließlich gemeinsamer `news.search`-Authorization; `mcp/workflow.py`: registrierte Workflow-Ausführung über `WorkflowService`; `mcp/content.py`: Audio-Content-Erzeugung über `AudioCreationService`; `mcp/file.py`: autorisierte File-Copy-Grenze über `FileCopyService`.
- `workflows_config.py`, `services/workflows.py`: statische Workflow-Registry aus `workflows.yaml`; Workflow-Key → serverseitiger Python-Pfad. `WorkflowService` persistiert ProgressMessage/WorkflowExecution vor dem Prozessstart, übergibt Runtime-Envelope + Payload via stdin an den separaten Prozess und überwacht dessen Exit asynchron. stdout/stderr des Subprozesses werden laufend in das Backend-Logging gespiegelt. Der normale Produktionspfad verwendet die beim App-Start injizierte langlebige DB-/Repository-Infrastruktur.
- `workflows/avalon_workflows`: bewusst kleines Workflow-Micro-SDK für out-of-process Avalon-Skripte. `AvalonWorkflowClient` liest den stdin-Envelope einmalig, verwendet Backend-URL und Agent-Key zur Token-Auflösung (sowie gegebenenfalls den Non-Interactive-Header) für eigene REST- und MCP-Aufrufe für Runtime-Progress, Tools, stateless LLM, Agent-Messages und Workflow-Confirmations. `ConfirmationTable` bietet einen fluent, transportunabhängigen Builder für tabellarische Confirmations: Columns werden mit kanonischen `str|int|float|bool|date|datetime`-Typen definiert, Rows positions- oder key-basiert hinzugefügt und dabei gegen das Schema validiert; nach der ersten Row ist das Schema eingefroren, `to_dict()` verlangt mindestens eine Column und Row. `confirm(table_or_dict)` akzeptiert entweder eine `ConfirmationTable` oder den vollständigen rohen Confirmation-Payload, blockiert bis zur Human-Entscheidung und liefert die vollständigen angereicherten Rows zurück; Cancel wird als `ConfirmationCancelled` exponiert. Die Workflow-Einstiegspunkte verwenden den asynchronen Context Manager; die Transportressourcen werden nach jedem Aufruf freigegeben; `payload_as_list()` normalisiert ausschließlich semantisch eindeutige Listenformen.
- `workflows/create-podcast-list.py`: erster realer Avalon-Scripting-Workflow. Erwartet eine URL-Liste, lädt jeden Artikel über `web.httpx_fetch`, erzeugt pro Artikel mit separaten stateless LLM-Aufrufen Episode A als Wiedergabe des Artikels und Episode B als eigenständige kritische KI-Einordnung und schreibt beide über `content.create-audio` als MP3 nach `/tmp/avalon/audio`. Fehler eines Artikels werden per Progress gemeldet und überspringen nur diesen Artikel; die übrige Liste läuft weiter.
- `workflows/podcasts.py`: lädt Themen und Prompts aus `~/.avalon/workflows/podcasts.yaml`, erstellt pro Thema eine Chat-Nachricht mit Quellenlink und eine MP3 unter `~/Music/Avalon/Podcasts`.

### Backend: Runtime, Audio und TTS-Adapter

- `backend/app/runtime/base.py:ModelRuntime` Protocol ist text-only: async `health`, `warm_up`, `generate_text`; `generate_text_stream(messages)` für Chatantworten. STT gehört nicht zum Runtime-Vertrag.
- `backend/app/services/think_mode_decision.py:ThinkModeDecision`: transient `think_mode="auto"`-Entscheidung für Chat- und Audio-Turns (bei aktivem Audio-Call übersprungen → `False`). Nutzt `settings.think_mode_decision_model_key` (`avalon_prompt_analysis`), `keep_alive="12h"`, `think=False`, `RESPONSE_FORMAT`. Schwellenwerte: `think_mode_short_prompt_chars=100`, `think_mode_long_prompt_chars=4000`.
- `backend/app/models_config.py`: `ollama_servers` ist der autoritative Katalog; jeder Server liefert `base_url` für seine Modelle. Modell-Keys sind serverübergreifend eindeutig, `default` ist erforderlich; `long_term_memory` wird nur konfiguriert eingelesen; `visible: bool` steuert Sichtbarkeit in `GET /api/v1/llm`; `think_mode: bool | "auto" | None`.
- `backend/app/runtime/base.py:ModelRuntime` Protocol ist text-only: async `warm_up`, `generate_text`, `generate_text_messages(messages)`; `generate_text_stream(messages)` für Chatantworten. STT gehört nicht zum Runtime-Vertrag.
- `backend/app/runtime/ollama.py:OllamaRuntime`: Prozess-State-LLM je Inferenz lazy auflösen; aktive Text-/Titel-Inferenz zählen und LLM-Switch während Inferenz blockieren. Alle `/api/chat`-Inferenzpfade verwenden die `base_url`, den Modellnamen und `num_ctx` des aktiven Modells; es gibt keine Ollama-Discovery oder Startup-Erreichbarkeitsprüfung. Tool-Turns können Content und native Tool-Calls streamen, non-streaming Tool-Generierung bleibt separat verfügbar. Qwen2.5-Coder-Tool-Calls, die Ollama als eindeutiges JSON im Assistant-Content statt als `tool_calls` liefert, werden vor Ausgabe gepuffert und eng auf Ollamas natives Tool-Call-Format normalisiert.


- `backend/app/runtime/llama_cpp.py:LlamaCppRuntime`: geplanter text-only Stub.
- `backend/app/stt/whisper.py`: `FasterWhisperSttService`, `StreamingPcmChunker`, `AudioChunk`, `merge_transcripts`; Whisper `small` strikt CPU/int8, `de`, beam 5; 10/2-Chunking, serialisierte blockierende Inferenz außerhalb des asyncio-Event-Loops, Lazy-/Idle-Lifecycle und Call-Residency.
- `backend/app/audio/capture.py`: `CaptureError`, `CapturedAudio`, `_DialogTurnBuffer`, `PipeWireRecorder`; PTT/Dialog über 16-kHz-mono-S16-PCM, laufende volle STT-Fenster an Sink liefern, finalen Tail beim Stop erzeugen; Dialog ignoriert Stille vor Sprache und endet über konfigurierte Nachsprechstille; kein Duration-Limit; Abort/Cleanup und SIGINT→kill.
- `backend/app/tts/base.py`: `TextToSpeech.synthesize(text, voice)->bytes`, `synthesize_streaming`, `unload()` und Voice-Mappings; `tts/factory.py` wählt den Qwen-Adapter.
- `backend/app/tts/faster_qwen3_tts.py`: HTTP-/Docker-Adapter mit Emoji-Filterung, Text- und Audio-Chunking, WAV-Zusammenführung, Containerstart, Readiness, einmaliger Wiederholung vor Audioausgabe eines Abschnitts und Unload.

### Frontend

- `frontend/src/main.ts`: Root nach Tauri-Window-Label (`chat` → ChatWindow, `management` → ManagementWindow, sonst App); initialer Chat-Titel `New Chat - Avalon`; Browser-Entwicklung ohne Tauri; Bootstrap-Fehler loggen.
- `ManagementWindow.vue`: Management-Container mit Tabs `Permissions`, `Confirmations`, `Logs` und `Tasks`; Permission- und Workflow-Confirmation-Verhalten sowie Log-Streaming bleiben unverändert.
- `components/ConfirmationGrid.vue`: generischer Avalon-Grid-Renderer auf AG Grid Community; rendert Avalon-eigenes Grid-Modell mit sichtbaren/editierbaren Columns, Cell-Validation und Row-Multi-Selection. Gefilterte Selection-Aktionen und programmgesteuerte Updates bleiben über das generische Modell zugänglich; Permission- und Workflow-Confirmation-Semantik bleiben außerhalb des Renderers.

- `App.vue`: Backend-Readiness/UI-Config, companion/Sprites (`standard/listening/thinking/speaking`, 1 s je Sprite), unabhängiger Pending-Ballon; Pending aggregiert Authorization-Requests und Workflow-Confirmations und wird über deren SSE-Invalidierungen neu geladen. CORS-lesbare Bilder, Alpha-Shapes, Drag-Schwelle, Doppelklick, Skalierung 50–150 % mit persistentem `companion_zoom` aus `~/.avalon/user-settings.yaml`; serialisierte native Resize/Shape-Neuberechnung. Globaler Call: Warm-up, Greeting, Listener/Processing/TTS-Schleife, Audio-Call-Status-Refresh über zentrale Broker-Invalidierung statt Idle-Polling, TTS-Queue aus gebundenem Textchat, Exit. Abhängigkeiten: `uiConfig`, Lifecycle, InputShape, ChatWindow, companionState, EventBroker, RuntimeWarmup, WindowDrag/Title.
- `services/dialogTextSegments.ts`, `dialogSpeech.ts`, `streamingAudio.ts`: Dialog-TTS-Streaming (`DialogTextSegments`: Satz-/Zeilenumbruch-Chunker; `DialogSpeech`: serielle `POST /api/v1/tts/streaming`-Queue, `discardPending()`/`stop()`, `notifyTtsPlaybackEnded`; `StreamingAudio`: Web-Audio-WAV-Chunk-Scheduler, `onWaiting`). Chat-Vorlesen nutzt ebenfalls `streamingAudio.ts` (Send stoppt Wiedergabe).
- `ChatWindow.vue`: New Chat + Sidebar (Pinned separat); CRUD/Export/Dialogs, Streaming, Markdown/Milkdown, Sidebar-Splitter, Nachrichtenaktionen/-zeiten, Workflow-Progress-Decorator, Read aloud, PTT mit Countdown/Quick-release, Call-Delegation und Event-Recovery. Die Sidebar öffnet außerdem einen Chat-Suchdialog: debouncte Suche über die Backend-API, Relevanz-/Neueste-Sortierung, sichere Texthervorhebung sowie Auswahl über die bestehende Chat-Navigation. Persistierte User-Nachrichten außer der ersten können im Idle-Zustand nach Bestätigungsdialog mitsamt nachfolgenden Nachrichten gelöscht werden; nach erfolgreichem Backend-Delete lädt die Ansicht die Persistenz neu. Erfolgreiches Kopieren einer Nachricht zeigt direkt am Copy-Icon zwei Sekunden lang ein nachrichtenbezogenes `Kopiert`-Feedback ohne Layoutverschiebung; Timer werden bei Nachrichtenentfernung und Unmount bereinigt. Rendert bei jeder Nachricht ein kreisrundes 100px-Portrait (User rechts, message-gebundener Agent bzw. Chat-/Default-Fallback links) und agent-spezifische Rollenbeschriftung neben dem Nachrichtenballon; Agent-Daten stammen aus reactivem frontend/src/services/agents.ts Cache. Export bietet Markdown als Datei-Download oder denselben Markdown-Inhalt per Clipboard mit Assistant-Headern "### Assistant (<agent_name>)"; das Export-Submenu darf die Sidebar-Grenze überragen.. ProgressMessages bleiben an ihrer ursprünglichen chronologischen Position; `workflow_execution` und `chats_changed` invalidieren den Zustand und laden ihn aus der Persistenz neu; aufeinanderfolgende Chat-Invalidierungen werden pro Microtask gebündelt, und ältere Listenantworten dürfen keinen neueren Zustand überschreiben. Es gibt kein sekündliches Chat-Polling. Send/Recording bei sichtbarer Generation blockiert, Composer bleibt editierbar; Modell-, Agent- und Think-Dropdowns unterhalb des Composers laden ihren jeweiligen Zustand und sind bei Generierung bzw. Wechsel deaktiviert. Das Think-Dropdown übernimmt Capability und Default vom aktiven Modell und übergibt die lokale Auswahl an Chat und Audio-Call-Start. Beim Öffnen eines Chats stellt die Auswahl dessen zuletzt erfolgreich verwendetes Modell und Think-Wert wieder her, bei unbekanntem Modell den Default. Das Modell-Dropdown nutzt den gemeinsamen `/llm set`-Wechsel; das Agent-Dropdown persistiert bestehende Chatwechsel über `PUT /chats/{id}/agent`, aktualisiert den Agent-Token und übergibt die transiente Auswahl beim ersten Textturn. Text im aktiven Call außer laufendem gebundenem Turn möglich; Audio-Placeholder bis Transkript.
- `services/backend.ts`: fachliche HTTP-Aufrufe verwenden zentral den aktuell gesetzten lokalen Agent-Bearer; `/ui/token?agent_id=...` liefert tokenfrei einen frischen Bearer für einen bekannten Agent. Beim Aktivieren eines persistierten Chats setzt `ChatWindow.vue` vor dessen fachlichen Requests einen frisch geladenen Token des effektiven Chat-Agents; separate Webviews besitzen eigenen Token-State. Globaler LLM-Status und -Wechsel via `GET`/`PUT /llm`. Die Chat-Suche ruft `GET /chats/search` mit `q` und `sort` auf. Persistierte Chat-CRUD einschließlich Agentwechsel und `DELETE /chats/{chat_id}/messages/{message_id}/following`, Text/Audio/Dialog-SSE, Workflow-Progress- und Workflow-Confirmation-Invalidierungen, Confirmation-Pending/Confirm/Cancel, TTS, Playback-Ende. Parsed `chat/processing/chunk/transcript_chunk/transcript_error/done/error`; `done` getrennt vom EOF, `AbortSignal`, unvollständige Streams ablehnen. Workflow-Invalidierungen führen zum Reload aus dem Backend statt zu einer zweiten Client-State-Wahrheit. Vor Änderung von API/Transport immer prüfen.
- `composables/useTransientChat.ts`: sichtbarer/transienter und persistierter Zustand, parallele Chatstreams, same-chat-Sperre, EOF-Finalisierung, Rollback, Audio-Placeholder/Transkript/Kontext, Dialog-Pending-Übergang, stale Callbacks. Fehler mit Kontext nach `console.error`, erwartete Abbrüche ruhig.
- `types/chat.ts`: Chat-Conversation unterscheidet persistierte Text-/Audio-Darstellung und Workflow-Progress; Progress enthält Workflow-/Lifecycle-Daten und den sichtbaren Message-Stack. Mit Hook/ChatWindow prüfen.
- `uiConfig.ts`: tokenfreier Bootstrap über `GET /ui/config`, In-flight-Sharing und Webview-Cache; Transportfehler und HTTP-5xx werden nach dem Initialversuch bis zu 10-mal im Abstand von 500 ms retried, andere HTTP-Fehler unmittelbar propagiert. Liefert neben companionname/Greeting/Bildern/Animationen/Sprites den lokalen Bearer-Token des Default-Agent für nachfolgende fachliche Frontend-Requests.
- `services/chatExport.ts`: Detail neu laden, gespeichertes Markdown chronologisch, `User`/companionname-H1, `---` nur zwischen Nachrichten, Dateiname säubern, Tauri Save/FS; Cancel No-op.
- `services/companionState.ts`: Tauri-Ereignis `companionVisualState` + `backendPending`, visueller Zustand getrennt von Pending.
- `services/runtimeWarmup.ts`: Webview-single-flight, 60-s-Erfolgsthrottle, Fehler loggen/`false` ohne Chatfehler.
- `services/messageTime.ts`: heute `HH:mm`, sonst `YYYY-MM-DD HH:mm`, persistierte Zeit oder pro transientem Objekt gecacht.
- `services/appLifecycle.ts`, `chatWindow.ts`, `windowDrag.ts`, `inputShape.ts`, `windowTitle.ts`: Tauri-Grenzen zu `src-tauri/src/main.rs` bzw. `input_shape.rs`.
- `components/MarkdownComposer.vue`: MilkdownProvider, v-model, Keyboard/Toolbar; `MarkdownComposerEditor.vue`: CommonMark/GFM, kanonische Markdown-Synchronisierung, Formatbefehle/Toolbar. `MarkdownMessage.vue`: Markdown ohne Raw HTML, Tabellen/Listen/Links, highlight.js, Code-Copy, HTML/Plaintext für Copy/TTS, Links via `externalLinks.ts`; `externalLinks.ts` erlaubt nur http/https/mailto/tel, Tauri opener oder Browser-Tab.
- `services/backendLifecycle.ts`: Snapshot/Status/Logs aus `src-tauri/src/backend.rs`.

### Tauri und Desktop-Dateien

- `src-tauri/src/main.rs`: Backend-Status, Icon, Snapshot/Input-shape/Resize/Chat-fokus/Exit Commands; companion-close Exit, Chat-close hide.
- `src-tauri/src/backend.rs`: Hosting-Adresse aus `~/.avalon/config.yaml` laden und per Tauri-Command an Vue bereitstellen; Health-Readiness-Polling (`HEALTH_ATTEMPTS=50`, `HEALTH_RETRY_DELAY=200ms`, `HEALTH_IO_TIMEOUT=250ms`) des unabhängig gestarteten Backends, Status und Meldungen puffern, technische Fehler auf stderr.
- `src-tauri/src/input_shape.rs`: X11 SHAPE, Frontend-Rechtecke, native Window-ID; Alpha-Masken, Controls künftig unionieren.
- `src-tauri/tauri.conf.json`: Window-Definitionen, Chat min `700x500`, initial `1100x800`.
- `data/blueprints/desktop/avalon.desktop`: Launcher/Icon via `AVALON_ROOT`, Dev-Tauri, `StartupWMClass`; `deploy/install-desktop-entry.sh` substituiert/installiert nach `~/.local/share/applications`.
- `src-tauri/icons/icon.png`: App- und Window-Icon.

## Tests und Fixtures

- Chat: `tests/backend/test_chat_contract.py`, `test_chat_service.py`; Persistenz `test_chat_repository.py`, `test_chat_search.py`, `test_chats_contract.py`; Kontext `test_context_compression_service.py`; Summary `test_chat_summary.py`.
- Runtime/LLM: `test_runtime_blueprint.py`, `test_ollama_runtime.py`, `test_llm_command.py`; reale Ollama-Integration `tests/integration/test_ollama_integration.py` (Marker, aktive lokale Gemma; Cancel bewusst nicht real).
- Audio/STT: `test_audio_capture.py`, `test_audio_chat_contract.py`, `test_audio_dialog.py`, `test_audio_text_chat.py`, `test_whisper_stt.py`; reale faster-whisper-Transkription von `tests/data/german-transcription.wav` läuft im normalen Pytest-Lauf; Mikrofonintegration `tests/integration/test_audio_capture_integration.py` mit `AVALON_TEST_MICROPHONE=1`.
- TTS: `test_tts_contract.py`, `test_tts_service.py`, `test_tts_factory.py`, `test_tts_faster_qwen3.py` und `test_faster_qwen3_container.py`; manueller HITL-Test über MCP `create_audio`.
- HITL: `tests/integration/hitl_tests.py` aktiviert reale HITL-Tests ausschließlich über `AVALON_RUN_HITL_INTEGRATION`. Die Tests verwenden `HITLTestClient` für Token-Auflösung sowie REST- und MCP-Aufrufe. `test_hitl_token_smoke.py` prüft gegen ein laufendes Backend die Token-Auflösung für den Default-Agenten; `test_hitl_llm_switch.py` enthält getrennte Happy-Path-Tests für `/llm set qwen` und die direkte Qwen-Inferenz über die konfigurierte Runtime. `test_hitl_memories.py` führt mit Kenny über MCP den realen Save/Search/Update/Search/Forget-Lebenszyklus einer Memory aus. `test_serena_mcp.py` startet Serena direkt per stdio-MCP, lokalisiert `AvalonState` und gibt alle statisch auflösbaren Referenzen aus. Ohne Aktivierung werden sie übersprungen.
- UI/User-Konfiguration: `test_ui_config_contract.py`, `test_portrait_assets_contract.py`, `test_user_config.py`, `test_config.py`, `test_health.py`.
- Commands/MCP/Musik/Web/Workflow/Content/File/Mail: `test_commands.py`, `test_mcp_music.py`, `test_mcp_web.py`, `test_mcp_content.py`, `test_audio_creation_service.py`, `test_file_copy.py`, `test_mail.py`, Workflow-MCP-/Service-/Runtime-Contract-Tests, `test_web_search_service.py`, `test_music_service.py`, `test_music_repository.py`, `test_music_adapters.py`; Agent-/MCP-/ToolRunner-Tests prüfen Bearer→Agent-Auflösung, agent-spezifische Discovery, zentrale Authorization, generischen Dispatch, Request-`_meta`-Kontext, Caching und Call-Deduplizierung. Mail-Tests prüfen Providerwechsel, Gmail-Metadaten/Thread-Suche, Special-Use-Ordner und Zeitgrenzen per Fake-IMAP. Tavily-Tests: `test_tavily_news_service.py`, `test_tavily_web_service.py` sowie MCP-/Authorization-Tests in `test_mcp_web.py`; HITL gegen die echte Tavily-API über `tests/integration/test_tavily_news_integration.py` mit dem gemeinsamen HITL-Aktivierungsmechanismus. Integrationen: `tests/integration/test_music_mcp.py`; `test_api_documentation.py` generiert deterministisch `docs/api/openapi.json`, `fastapi.md` und `mcp.md` aus den tatsächlichen FastAPI- und MCP-Contracts; opt-in MCP/Ollama-Spike `test_mcp_ollama_tool_calling_spike.py` mit bewusst volatiler lokaler Modellmatrix.
- Frontend: `tests/frontend/App.spec.ts`, `ChatWindow.spec.ts`, `ManagementWindow.spec.ts`, `ConfirmationWindow.spec.ts`, `ConfirmationGrid.spec.ts`, `useTransientChat.spec.ts`; bei konkreten Flows ggf. auch `backend.spec.ts`, `backend.dialog.spec.ts`, `backendConfig.spec.ts`, `dialogSpeech.spec.ts`, `streamingAudio.spec.ts`, `useTransientChat.dialog.spec.ts`, `MarkdownMessage.spec.ts`, `externalLinks.spec.ts` prüfen. ConfirmationGrid-Tests decken die reale AG-Grid-Grenze einschließlich Modellabbildung, stabiler Row-IDs und Selection-Events ab.
- `tests/backend/test_think_mode.py`, `test_think_mode_decision.py`, `test_remove_legacy_web_ai_results_migration.py`.
- Entfernt: `tests/backend/test_daily_news_workflow.py` (`29fe7973`).
- Alembic `0030_remove_legacy_web_ai_results.py`: Legacy-Web-AI-MCP-Capabilities entfernt (`562d7273`); `news`-Category aus `agents.yaml` entfernt (`949f2abe`).

- Fixture `tests/data/german-transcription.wav`: kleine reale faster-whisper-Integration für den CPU/int8-Produktions-STT-Pfad.

## Änderungsnavigation

| Änderung | Zuerst prüfen |
| --- | --- |
| Öffentlicher Chatvertrag | `api/schemas.py`, `routes/chat.py`, `services/chat.py`, `frontend/src/types/chat.ts`, `services/backend.ts`, `useTransientChat.ts`, Chat-Backend/Frontend-Tests |
| Chatpersistenz | `main.py`, Chat-Schemas/Route/Service, `persistence/database.py`, `models.py`, Alembic `0001`–`0004`, Frontend Backend/Hook/Window und Tests |
| Attachments | `models.py`, `attachment_repository.py`, `services/attachments.py`, Alembic `0007`, Attachment-Route/Schemas, Chat-Detail-Route, `backend.ts`/Hook/ChatWindow und Backend-/Frontend-Tests |
| Kontextkompression | `services/context_compression.py`, Chat/Audio-Service, Modelle/Repository/Config, Chat/Audio-Routen und -Schemas, ChatWindow/Hook/backend/types, Kompressions-/Chat-/Audio-Tests |
| Runtime-Vertrag | `runtime/base.py`, `ollama.py`, `llama_cpp.py`, `services/chat.py`, Runtime/Ollama/Integrationstests; Runtime bleibt text-only |
| Commands/Help oder LLM-Auswahl | `commands/base.py`, Parser, Registry, Factory, betroffene Commands einschließlich `help.py`, `state.py`; bei LLM-Auswahl zusätzlich `ollama.py`/`config.py`; Command-/LLM-/State-/Ollama-Tests |
| Audio-Chat/Dialog/STT | `audio/capture.py`, `stt/whisper.py`, `services/audio_text_chat.py`, Audio-Call/State, Audio-Route/Router/Schemas, ChatWindow/Hook/backend/types, Audio-/STT-/Dialog-/Frontendtests; bei LLM-Grenze `runtime/base.py`/`ollama.py` |
| companion-Feedback | Audio-Service/Route, Frontend Backend/Hook/ChatWindow/companionState/CallEvents/Warmup/App/Styles/UIConfig, Audio- und Dialog-/App-Tests |
| TTS | `tts/base.py`, Factory, Qwen-Adapter und Container, TtsService/Route, Config und TTS-Tests; optional reale Integrationen |
| Netzwerk/CORS | `config.py`, `main.py`, Startscript, Frontend `backend.ts`, Config/Health-Tests |
| Agent-Identifikation/HTTP | `main.py`, `mcp/security.py`, API-Agent-Dependency/Wiring, `mcp/server.py`, `services/tool_runner.py`, Workflow-Service/-Runtime-Route, `routes/ui.py`, `frontend/src/uiConfig.ts`, `services/backend.ts`, Agent-/UI-/API-/MCP-/Workflow-Tests |
| Frontend-Chat | ChatWindow, Hook, Backend, Types, Markdown-Komponenten, Links, ChatWindow-Service/Main, Frontendtests, Chat-Schemas/Route |
| Confirmation/HITL/Permissions/Workflow-Confirmations | ConfirmationWindow, ConfirmationGrid und generisches Grid-Modell, Authorization- und Workflow-Confirmation-Frontend-Service/-Types, App/Pending/SSE, Frontend Main/Styles, Tauri Main/Config, Authorization- und Workflow-Routen/-Schemas, Workflow-Confirmation-Manager/Micro-SDK sowie Confirmation-/Authorization-/Workflow-Tests |
| Desktop-Shell | Tauri Main/Backend/Config/Icon, Desktop Entry/Installer, Frontend Main/App/ChatWindow/ConfirmationWindow/Window-Services/Styles, User-Settings/companion-Zoom, App-Tests |
| Native Inputregionen | `input_shape.rs`, Tauri Main, Frontend InputShape/App/Styles, App-Tests; Alpha-Regionen/CORS und post-resize Geometrie erhalten |
| MCP/Capabilities | `main.py`, `mcp/server.py`, `mcp/music.py`, `mcp/web.py`, `mcp/workflow.py`, `mcp/content.py`, `mcp/file.py`, `services/tool_runner.py`, `authorization`, `persistence/authorization_repository.py`, `services/web_search.py`, `services/workflows.py`, `services/audio_creation.py`, `services/file_copy.py`, `workflows_config.py`, MusicService/Repository/Playlist/Player, TTS-Adapter, `pyproject.toml`, MCP-/ToolRunner-/Authorization-/Web-/Musik-/Workflow-/Content-/File-Tests, optionale Integrationen/Spikes |
| Workflow-Lifecycle/Progress | `mcp/workflow.py`, `services/tool_runner.py`, `services/workflows.py`, Workflow-Runtime-Route/Schemas, `persistence/models.py`, Chat-/Workflow-Repositories, Alembic-Migration, Chat-Detail-Projektion, `frontend/src/types/chat.ts`, `services/backend.ts`, `ChatWindow.vue`/Workflow-Decorator sowie Workflow-Runtime-/Service-/MCP-/Frontend-Tests |
| Workflow-Skripte/SDK | `workflows.yaml`, `workflows_config.py`, `services/workflows.py`, `workflows/avalon_workflows`, betroffenes Skript unter `workflows/`, verwendete MCP-Capabilities und stateless LLM-Route; Workflow-/Capability-Tests |
| Agenten im Chat | `agents_config.py`, `state.py`, `commands/agent.py`, Command-Registry/-Factory, `services/chat.py`, `services/context_compression.py`, `persistence/chat_repository.py`, Agent-/Chat-/Command-/Kompressions-/Authorization-Tests |

## Architekturgrenzen und Status

- Anwendung hängt an `ModelRuntime`, nicht an konkreten Runtimes — `docs/adrs/04-local-llm-runtime.md`.
- Modell, Audio und TTS bleiben im Python-Backend — `docs/adrs/03-backend-fastapi.md`.
- Feste Loopback-Bindung — `docs/adrs/05-loopback-http-communication.md`.
- Nativer Gemma-Audiopfad ist abgelöst: Audio wird lokal mit faster-whisper transkribiert und danach ausschließlich über den text-only `ModelRuntime` verarbeitet. `docs/adrs/06-native-gemma-audio.md` beschreibt damit eine überholte frühere Entscheidung.
- TTS hinter Python-Adapter — `docs/adrs/07-tts-output.md` (historische Engine-Entscheidung); aktuelle Umstellung: `docs/req/features/10-faster-qwen3-tts.md`.
- Dieser Index ist kompakt, nicht autoritativ — `docs/adrs/08-incremental-repo-map-as-ai-working-index.md`.
- Kleine lokale Patches erst nach genauer Quellprüfung, dann Finaldiff/Testreview — `docs/adrs/09-prompt2code-source-patching.md`.
- MCP ist die einheitliche Capability-Grenze; Capability-Verträge, agent-spezifische Discovery und Authorization gelten transportunabhängig. Inter-Process-MCP bleibt erforderlich, ein späterer In-Process-Pfad darf nur eine semantisch und sicherheitsseitig äquivalente Optimierung sein — `docs/adrs/10-mcp-as-unified-capability-interface.md`.
- Implementiert: FastAPI/Health/Streaming-Chat, persistierte Chats/Kompression, abstrakte Conversation-Messages mit Text-/Workflow-Progress-Darstellung, WorkflowExecution-Lifecycle mit Runtime-API/SSE-Invalidierung, text-only Ollama-Runtime, Tauri-Shell/Backend-Lifecycle/companion-Interaktion/X11-Input-Shape, Chat-UI/Markdown, PTT/Dialog/Call mit CPU-faster-whisper-STT, MCP-Musik/Websuche/Web-Content/Workflow-Ausführung/Audio-Content-Erzeugung/File-Copy, lokales TTS inkl. companion Call read-aloud.
- Verträge/Stubs: llama.cpp-Runtime. Nicht vorhanden: Production Packaging.
- Offen: finale lokale LLM-Runtime und manuelle Abnahme der Qwen-TTS-Integration.
