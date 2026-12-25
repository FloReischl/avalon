# FastAPI API

> Generated from the FastAPI OpenAPI contract. Do not edit manually.

API: Avalon Backend
OpenAPI: 3.1.0

The complete machine-readable contract is available in `openapi.json`.

## Endpoints

### `GET /api/v1/admin/logs`

Get Logs

Return the current backend log snapshot.

Operation ID: `get_logs_api_v1_admin_logs_get`

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/LogSnapshot"
        }
      }
    },
    "description": "Successful Response"
  }
}
```

### `GET /api/v1/admin/logs/stream`

Stream Logs

Operation ID: `stream_logs_api_v1_admin_logs_stream_get`

**Parameters**

```json
[
  {
    "in": "query",
    "name": "after",
    "required": true,
    "schema": {
      "minimum": 0,
      "title": "After",
      "type": "integer"
    }
  }
]
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {}
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `GET /api/v1/agents`

List Agents

Return all configured and reconciled agents.

Operation ID: `list_agents_api_v1_agents_get`

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "items": {
            "$ref": "#/components/schemas/AgentResponse"
          },
          "title": "Response List Agents Api V1 Agents Get",
          "type": "array"
        }
      }
    },
    "description": "Successful Response"
  }
}
```

### `GET /api/v1/assets/companion/greeting`

Companion Greeting Audio

Return the configured greeting audio of the requested agent.

Operation ID: `companion_greeting_audio_api_v1_assets_companion_greeting_get`

**Parameters**

```json
[
  {
    "in": "query",
    "name": "agent_key",
    "required": false,
    "schema": {
      "default": "default",
      "title": "Agent Key",
      "type": "string"
    }
  }
]
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {}
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `GET /api/v1/assets/companion/images/{key}`

Companion Image

Return one configured image of the effective companion by logical key.

Operation ID: `companion_image_api_v1_assets_companion_images__key__get`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "key",
    "required": true,
    "schema": {
      "title": "Key",
      "type": "string"
    }
  },
  {
    "in": "query",
    "name": "agent_key",
    "required": false,
    "schema": {
      "default": "default",
      "title": "Agent Key",
      "type": "string"
    }
  }
]
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {}
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `GET /api/v1/assets/portraits/agents/{agent_key}`

Agent Portrait

Return the configured agent portrait or fallback to unknown agent portrait.

Operation ID: `agent_portrait_api_v1_assets_portraits_agents__agent_key__get`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "agent_key",
    "required": true,
    "schema": {
      "title": "Agent Key",
      "type": "string"
    }
  }
]
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {}
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `GET /api/v1/assets/portraits/user`

User Portrait

Return the user portrait image or fallback to unknown agent portrait.

Operation ID: `user_portrait_api_v1_assets_portraits_user_get`

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {}
      }
    },
    "description": "Successful Response"
  }
}
```

### `GET /api/v1/attachments/{attachment_id}/download`

Download Attachment

Download one immutable Avalon attachment.

Operation ID: `download_attachment_api_v1_attachments__attachment_id__download_get`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "attachment_id",
    "required": true,
    "schema": {
      "title": "Attachment Id",
      "type": "integer"
    }
  }
]
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {}
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `POST /api/v1/audio/call/end`

End Audio Call

End the call and re-enable Whisper's idle lifecycle.

Operation ID: `end_audio_call_api_v1_audio_call_end_post`

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/AudioCallStatusResponse"
        }
      }
    },
    "description": "Successful Response"
  }
}
```

### `POST /api/v1/audio/call/speech/consume`

Consume Audio Call Speech

Return and clear one assistant response reserved for companion TTS.

Operation ID: `consume_audio_call_speech_api_v1_audio_call_speech_consume_post`

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "additionalProperties": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ]
          },
          "title": "Response Consume Audio Call Speech Api V1 Audio Call Speech Consume Post",
          "type": "object"
        }
      }
    },
    "description": "Successful Response"
  }
}
```

### `POST /api/v1/audio/call/start`

Start Audio Call

Warm LLM and Whisper before publishing an active audio call.

Operation ID: `start_audio_call_api_v1_audio_call_start_post`

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/AudioCallStartRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/AudioCallStatusResponse"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `GET /api/v1/audio/call/status`

Get Audio Call Status

Return the global audio-call state for any frontend window.

Operation ID: `get_audio_call_status_api_v1_audio_call_status_get`

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/AudioCallStatusResponse"
        }
      }
    },
    "description": "Successful Response"
  }
}
```

### `POST /api/v1/audio/call/turn/complete`

Complete Audio Call Turn

Mark the active companion call turn complete after local TTS playback.

Operation ID: `complete_audio_call_turn_api_v1_audio_call_turn_complete_post`

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/AudioCallStatusResponse"
        }
      }
    },
    "description": "Successful Response"
  }
}
```

### `POST /api/v1/audio/dialog/turn`

Create Dialog Turn

Wait for one speech turn and stream Gemma's response.

Operation ID: `create_dialog_turn_api_v1_audio_dialog_turn_post`

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/AudioResponseRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {}
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `POST /api/v1/audio/recording/abort`

Abort Audio Recording

Discard an active backend-local microphone recording.

Operation ID: `abort_audio_recording_api_v1_audio_recording_abort_post`

**Responses**

```json
{
  "204": {
    "description": "Successful Response"
  }
}
```

### `POST /api/v1/audio/recording/start`

Start Audio Recording

Start one backend-local microphone recording.

Operation ID: `start_audio_recording_api_v1_audio_recording_start_post`

**Responses**

```json
{
  "204": {
    "description": "Successful Response"
  }
}
```

### `POST /api/v1/audio/recording/stop`

Stop Audio Recording

Stop capture and stream Gemma's response using prior chat context.

Operation ID: `stop_audio_recording_api_v1_audio_recording_stop_post`

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/AudioResponseRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {}
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `GET /api/v1/authorization-requests`

List Pending Authorization Requests

List all pending requests for the global permission inbox.

Operation ID: `list_pending_authorization_requests_api_v1_authorization_requests_get`

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "items": {
            "$ref": "#/components/schemas/PendingAuthorizationRequestResponse"
          },
          "title": "Response List Pending Authorization Requests Api V1 Authorization Requests Get",
          "type": "array"
        }
      }
    },
    "description": "Successful Response"
  }
}
```

### `POST /api/v1/authorization-requests/{request_id}/abort`

Abort Authorization

Abort the waiting agent operation.

Operation ID: `abort_authorization_api_v1_authorization_requests__request_id__abort_post`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "request_id",
    "required": true,
    "schema": {
      "title": "Request Id",
      "type": "string"
    }
  }
]
```

**Responses**

```json
{
  "204": {
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `POST /api/v1/authorization-requests/{request_id}/confirm`

Confirm Authorization

Resume one pending request with the selected original items.

Operation ID: `confirm_authorization_api_v1_authorization_requests__request_id__confirm_post`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "request_id",
    "required": true,
    "schema": {
      "title": "Request Id",
      "type": "string"
    }
  }
]
```

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/AuthorizationDecisionRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "204": {
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `POST /api/v1/chat`

Create Chat Response

Persist and stream one text-chat turn as Avalon SSE events.

Operation ID: `create_chat_response_api_v1_chat_post`

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/ChatRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {}
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `GET /api/v1/chats`

List Chats

Return all persistent chats ordered by recent activity.

Operation ID: `list_chats_api_v1_chats_get`

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "items": {
            "$ref": "#/components/schemas/ChatSummaryResponse"
          },
          "title": "Response List Chats Api V1 Chats Get",
          "type": "array"
        }
      }
    },
    "description": "Successful Response"
  }
}
```

### `GET /api/v1/chats/search`

Search Chats

Search persisted chat titles and normal message contents.

Operation ID: `search_chats_api_v1_chats_search_get`

**Parameters**

```json
[
  {
    "in": "query",
    "name": "q",
    "required": false,
    "schema": {
      "default": "",
      "title": "Q",
      "type": "string"
    }
  },
  {
    "in": "query",
    "name": "sort",
    "required": false,
    "schema": {
      "default": "relevance",
      "title": "Sort",
      "type": "string"
    }
  }
]
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/ChatSearchResponse"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `GET /api/v1/chats/{chat_id}`

Get Chat

Return one persistent chat with its complete message history.

Operation ID: `get_chat_api_v1_chats__chat_id__get`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "chat_id",
    "required": true,
    "schema": {
      "title": "Chat Id",
      "type": "integer"
    }
  }
]
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/ChatDetailResponse"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `PATCH /api/v1/chats/{chat_id}`

Rename Chat

Rename one persistent chat manually.

Operation ID: `rename_chat_api_v1_chats__chat_id__patch`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "chat_id",
    "required": true,
    "schema": {
      "title": "Chat Id",
      "type": "integer"
    }
  }
]
```

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/RenameChatRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/ChatSummaryResponse"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `DELETE /api/v1/chats/{chat_id}`

Delete Chat

Physically delete one persistent chat and its messages.

Operation ID: `delete_chat_api_v1_chats__chat_id__delete`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "chat_id",
    "required": true,
    "schema": {
      "title": "Chat Id",
      "type": "integer"
    }
  }
]
```

**Responses**

```json
{
  "204": {
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `PUT /api/v1/chats/{chat_id}/agent`

Set Chat Agent

Assign a configured agent using the same operation as /agent invite.

Operation ID: `set_chat_agent_api_v1_chats__chat_id__agent_put`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "chat_id",
    "required": true,
    "schema": {
      "title": "Chat Id",
      "type": "integer"
    }
  }
]
```

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/SetChatAgentRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/SetChatAgentResponse"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `DELETE /api/v1/chats/{chat_id}/messages/{message_id}/following`

Delete Messages Following

Delete a user message and every later chat message.

Operation ID: `delete_messages_following_api_v1_chats__chat_id__messages__message_id__following_delete`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "chat_id",
    "required": true,
    "schema": {
      "title": "Chat Id",
      "type": "integer"
    }
  },
  {
    "in": "path",
    "name": "message_id",
    "required": true,
    "schema": {
      "title": "Message Id",
      "type": "integer"
    }
  }
]
```

**Responses**

```json
{
  "204": {
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `GET /api/v1/chats/{chat_id}/permissions`

List Proactive Permissions

Show active grants/configured permissions for one chat's agent.

Operation ID: `list_proactive_permissions_api_v1_chats__chat_id__permissions_get`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "chat_id",
    "required": true,
    "schema": {
      "title": "Chat Id",
      "type": "integer"
    }
  }
]
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "items": {
            "$ref": "#/components/schemas/ProactivePermissionResponse"
          },
          "title": "Response List Proactive Permissions Api V1 Chats  Chat Id  Permissions Get",
          "type": "array"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `PUT /api/v1/chats/{chat_id}/permissions/{permission_id}`

Save Proactive Permission

Directly persist a proactive duration or permanent grant for this chat.

Operation ID: `save_proactive_permission_api_v1_chats__chat_id__permissions__permission_id__put`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "chat_id",
    "required": true,
    "schema": {
      "title": "Chat Id",
      "type": "integer"
    }
  },
  {
    "in": "path",
    "name": "permission_id",
    "required": true,
    "schema": {
      "title": "Permission Id",
      "type": "integer"
    }
  }
]
```

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/ProactivePermissionUpdateRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/ProactivePermissionResponse"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `PATCH /api/v1/chats/{chat_id}/pinned`

Set Chat Pinned

Persist the pinned state of one chat.

Operation ID: `set_chat_pinned_api_v1_chats__chat_id__pinned_patch`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "chat_id",
    "required": true,
    "schema": {
      "title": "Chat Id",
      "type": "integer"
    }
  }
]
```

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/SetChatPinnedRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/ChatSummaryResponse"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `GET /api/v1/events`

Events

Expose all existing local invalidations through one SSE connection.

Operation ID: `events_api_v1_events_get`

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {}
      }
    },
    "description": "Successful Response"
  }
}
```

### `GET /api/v1/llm`

Get Llm

Return selectable configured models and the active model.

Operation ID: `get_llm_api_v1_llm_get`

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/LlmStatusResponse"
        }
      }
    },
    "description": "Successful Response"
  }
}
```

### `PUT /api/v1/llm`

Set Llm

Switch the process-local model through the command's shared operation.

Operation ID: `set_llm_api_v1_llm_put`

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/SetLlmRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/LlmStatusResponse"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `POST /api/v1/llm/text`

Generate Text

Run non-streaming text inference without chat state or persistence.

Operation ID: `generate_text_api_v1_llm_text_post`

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/LlmTextRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/LlmTextResponse"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `POST /api/v1/messages/{message_id}/attachments`

Upload Attachment

Create one file attachment and directly link it to a message.

Operation ID: `upload_attachment_api_v1_messages__message_id__attachments_post`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "message_id",
    "required": true,
    "schema": {
      "title": "Message Id",
      "type": "integer"
    }
  }
]
```

**Request body**

```json
{
  "content": {
    "multipart/form-data": {
      "schema": {
        "$ref": "#/components/schemas/Body_upload_attachment_api_v1_messages__message_id__attachments_post"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "201": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/AttachmentResponse"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `POST /api/v1/runtime/warm-up`

Warm Up Runtime

Make the configured local model resident without creating chat state.

Operation ID: `warm_up_runtime_api_v1_runtime_warm_up_post`

**Responses**

```json
{
  "204": {
    "description": "Successful Response"
  }
}
```

### `GET /api/v1/tasks`

List Tasks

Operation ID: `list_tasks_api_v1_tasks_get`

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "items": {
            "$ref": "#/components/schemas/ScheduledTaskResponse"
          },
          "title": "Response List Tasks Api V1 Tasks Get",
          "type": "array"
        }
      }
    },
    "description": "Successful Response"
  }
}
```

### `POST /api/v1/tasks`

Create Task

Operation ID: `create_task_api_v1_tasks_post`

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/ScheduledTaskRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "201": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/ScheduledTaskResponse"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `GET /api/v1/tasks/{task_id}`

Get Task

Operation ID: `get_task_api_v1_tasks__task_id__get`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "task_id",
    "required": true,
    "schema": {
      "title": "Task Id",
      "type": "integer"
    }
  }
]
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/ScheduledTaskResponse"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `PUT /api/v1/tasks/{task_id}`

Update Task

Operation ID: `update_task_api_v1_tasks__task_id__put`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "task_id",
    "required": true,
    "schema": {
      "title": "Task Id",
      "type": "integer"
    }
  }
]
```

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/ScheduledTaskRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/ScheduledTaskResponse"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `DELETE /api/v1/tasks/{task_id}`

Delete Task

Operation ID: `delete_task_api_v1_tasks__task_id__delete`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "task_id",
    "required": true,
    "schema": {
      "title": "Task Id",
      "type": "integer"
    }
  }
]
```

**Responses**

```json
{
  "204": {
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `POST /api/v1/tasks/{task_id}/execute`

Execute Task

Operation ID: `execute_task_api_v1_tasks__task_id__execute_post`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "task_id",
    "required": true,
    "schema": {
      "title": "Task Id",
      "type": "integer"
    }
  }
]
```

**Responses**

```json
{
  "202": {
    "content": {
      "application/json": {
        "schema": {}
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `POST /api/v1/tts`

Synthesize Speech

Synthesize plain text and return one complete WAV response.

Operation ID: `synthesize_speech_api_v1_tts_post`

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/TtsRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {}
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `POST /api/v1/tts/playback-ended`

Playback Ended

Notify the backend that a frontend playback has stopped.

Operation ID: `playback_ended_api_v1_tts_playback_ended_post`

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/TtsPlaybackEndedRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "204": {
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `GET /api/v1/ui/config`

Ui Config

Return only configuration intentionally exposed to the frontend.

Operation ID: `ui_config_api_v1_ui_config_get`

**Parameters**

```json
[
  {
    "in": "query",
    "name": "agent_key",
    "required": false,
    "schema": {
      "default": "default",
      "title": "Agent Key",
      "type": "string"
    }
  }
]
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/UiConfigResponse"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `PUT /api/v1/ui/settings`

Update User Settings

Update user settings (e.g. companion zoom).

Operation ID: `update_user_settings_api_v1_ui_settings_put`

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/UserSettingsUpdateRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "additionalProperties": true,
          "title": "Response Update User Settings Api V1 Ui Settings Put",
          "type": "object"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `GET /api/v1/ui/token`

Ui Agent Token

Return a fresh local bearer token for one persisted agent.

Operation ID: `ui_agent_token_api_v1_ui_token_get`

**Parameters**

```json
[
  {
    "in": "query",
    "name": "agent_id",
    "required": false,
    "schema": {
      "anyOf": [
        {
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "title": "Agent Id"
    }
  },
  {
    "in": "query",
    "name": "agent_key",
    "required": false,
    "schema": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Agent Key"
    }
  }
]
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/AgentTokenResponse"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `GET /api/v1/workflow-executions/confirmations/pending`

Pending Confirmation

Expose the pending confirmation to Avalon’s local Human-UI boundary.

Operation ID: `pending_confirmation_api_v1_workflow_executions_confirmations_pending_get`

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "anyOf": [
            {
              "$ref": "#/components/schemas/WorkflowConfirmationResponse"
            },
            {
              "type": "null"
            }
          ],
          "title": "Response Pending Confirmation Api V1 Workflow Executions Confirmations Pending Get"
        }
      }
    },
    "description": "Successful Response"
  }
}
```

### `POST /api/v1/workflow-executions/confirmations/{confirmation_id}/cancel`

Cancel Confirmation

Operation ID: `cancel_confirmation_api_v1_workflow_executions_confirmations__confirmation_id__cancel_post`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "confirmation_id",
    "required": true,
    "schema": {
      "title": "Confirmation Id",
      "type": "string"
    }
  }
]
```

**Responses**

```json
{
  "204": {
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `POST /api/v1/workflow-executions/confirmations/{confirmation_id}/confirm`

Confirm Confirmation

Operation ID: `confirm_confirmation_api_v1_workflow_executions_confirmations__confirmation_id__confirm_post`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "confirmation_id",
    "required": true,
    "schema": {
      "title": "Confirmation Id",
      "type": "string"
    }
  }
]
```

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/WorkflowConfirmationSubmitRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "204": {
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `POST /api/v1/workflow-executions/{execution_id}/agent-message`

Create Agent Message

Persist one workflow-emitted assistant message in its chat.

Operation ID: `create_agent_message_api_v1_workflow_executions__execution_id__agent_message_post`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "execution_id",
    "required": true,
    "schema": {
      "title": "Execution Id",
      "type": "integer"
    }
  }
]
```

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/WorkflowAgentMessageRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "204": {
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `POST /api/v1/workflow-executions/{execution_id}/confirmation`

Request Confirmation

Block one owned running workflow until its confirmation is resolved.

Operation ID: `request_confirmation_api_v1_workflow_executions__execution_id__confirmation_post`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "execution_id",
    "required": true,
    "schema": {
      "title": "Execution Id",
      "type": "integer"
    }
  }
]
```

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/WorkflowConfirmationRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "items": {
            "additionalProperties": true,
            "type": "object"
          },
          "title": "Response Request Confirmation Api V1 Workflow Executions  Execution Id  Confirmation Post",
          "type": "array"
        }
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `PATCH /api/v1/workflow-executions/{execution_id}/runtime`

Update Runtime

Operation ID: `update_runtime_api_v1_workflow_executions__execution_id__runtime_patch`

**Parameters**

```json
[
  {
    "in": "path",
    "name": "execution_id",
    "required": true,
    "schema": {
      "title": "Execution Id",
      "type": "integer"
    }
  }
]
```

**Request body**

```json
{
  "content": {
    "application/json": {
      "schema": {
        "$ref": "#/components/schemas/WorkflowRuntimeUpdateRequest"
      }
    }
  },
  "required": true
}
```

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {}
      }
    },
    "description": "Successful Response"
  },
  "422": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HTTPValidationError"
        }
      }
    },
    "description": "Validation Error"
  }
}
```

### `GET /health`

Health

Report that the HTTP backend is ready.

Operation ID: `health_health_get`

**Responses**

```json
{
  "200": {
    "content": {
      "application/json": {
        "schema": {
          "$ref": "#/components/schemas/HealthResponse"
        }
      }
    },
    "description": "Successful Response"
  }
}
```

## Schemas

### `AgentResponse`

Public representation of one configured and persisted agent.

```json
{
  "description": "Public representation of one configured and persisted agent.",
  "properties": {
    "icon": {
      "title": "Icon",
      "type": "string"
    },
    "id": {
      "title": "Id",
      "type": "integer"
    },
    "key": {
      "title": "Key",
      "type": "string"
    },
    "name": {
      "title": "Name",
      "type": "string"
    },
    "portrait_url": {
      "title": "Portrait Url",
      "type": "string"
    }
  },
  "required": [
    "id",
    "key",
    "name",
    "icon",
    "portrait_url"
  ],
  "title": "AgentResponse",
  "type": "object"
}
```

### `AgentTokenResponse`

Bearer token for one persisted agent.

```json
{
  "description": "Bearer token for one persisted agent.",
  "properties": {
    "agentBearerToken": {
      "title": "Agentbearertoken",
      "type": "string"
    }
  },
  "required": [
    "agentBearerToken"
  ],
  "title": "AgentTokenResponse",
  "type": "object"
}
```

### `AttachmentResponse`

Metadata for one immutable attachment exposed to the UI.

```json
{
  "description": "Metadata for one immutable attachment exposed to the UI.",
  "properties": {
    "created_at": {
      "format": "date-time",
      "title": "Created At",
      "type": "string"
    },
    "id": {
      "title": "Id",
      "type": "integer"
    },
    "mime_type": {
      "title": "Mime Type",
      "type": "string"
    },
    "original_file_name": {
      "title": "Original File Name",
      "type": "string"
    },
    "size": {
      "title": "Size",
      "type": "integer"
    }
  },
  "required": [
    "id",
    "original_file_name",
    "mime_type",
    "size",
    "created_at"
  ],
  "title": "AttachmentResponse",
  "type": "object"
}
```

### `AudioCallStartRequest`

Start Avalon's one companion audio call, optionally bound to a chat.

```json
{
  "description": "Start Avalon's one companion audio call, optionally bound to a chat.",
  "properties": {
    "chat_id": {
      "anyOf": [
        {
          "exclusiveMinimum": 0.0,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "title": "Chat Id"
    },
    "think_mode": {
      "anyOf": [
        {
          "type": "boolean"
        },
        {
          "type": "null"
        }
      ],
      "title": "Think Mode"
    }
  },
  "title": "AudioCallStartRequest",
  "type": "object"
}
```

### `AudioCallStatusResponse`

Frontend-visible state of Avalon's one companion audio call.

```json
{
  "description": "Frontend-visible state of Avalon's one companion audio call.",
  "properties": {
    "active": {
      "title": "Active",
      "type": "boolean"
    },
    "chat_id": {
      "anyOf": [
        {
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "title": "Chat Id"
    },
    "pending_speech": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Pending Speech"
    },
    "turn_active": {
      "title": "Turn Active",
      "type": "boolean"
    }
  },
  "required": [
    "active",
    "chat_id",
    "turn_active"
  ],
  "title": "AudioCallStatusResponse",
  "type": "object"
}
```

### `AudioResponseRequest`

Conversation context accompanying a completed audio turn.

```json
{
  "description": "Conversation context accompanying a completed audio turn.",
  "properties": {
    "chat_id": {
      "anyOf": [
        {
          "exclusiveMinimum": 0.0,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "title": "Chat Id"
    },
    "messages": {
      "items": {
        "$ref": "#/components/schemas/ConversationMessage"
      },
      "title": "Messages",
      "type": "array"
    },
    "think_mode": {
      "anyOf": [
        {
          "type": "boolean"
        },
        {
          "type": "null"
        }
      ],
      "title": "Think Mode"
    }
  },
  "title": "AudioResponseRequest",
  "type": "object"
}
```

### `AuthorizationDecisionRequest`

One browser decision for a pending authorization request.

```json
{
  "description": "One browser decision for a pending authorization request.",
  "properties": {
    "approved_item_indexes": {
      "items": {
        "type": "integer"
      },
      "title": "Approved Item Indexes",
      "type": "array"
    },
    "duration_seconds": {
      "anyOf": [
        {
          "maximum": 31536000.0,
          "minimum": 1.0,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "title": "Duration Seconds"
    }
  },
  "title": "AuthorizationDecisionRequest",
  "type": "object"
}
```

### `Body_upload_attachment_api_v1_messages__message_id__attachments_post`

```json
{
  "properties": {
    "file": {
      "contentMediaType": "application/octet-stream",
      "title": "File",
      "type": "string"
    }
  },
  "required": [
    "file"
  ],
  "title": "Body_upload_attachment_api_v1_messages__message_id__attachments_post",
  "type": "object"
}
```

### `ChatDetailResponse`

One persistent chat including its complete message history.

```json
{
  "description": "One persistent chat including its complete message history.",
  "properties": {
    "agent_icon": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Agent Icon"
    },
    "agent_id": {
      "title": "Agent Id",
      "type": "integer"
    },
    "agent_key": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Agent Key"
    },
    "agent_name": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Agent Name"
    },
    "compression_error_code": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Compression Error Code"
    },
    "created_at": {
      "format": "date-time",
      "title": "Created At",
      "type": "string"
    },
    "id": {
      "title": "Id",
      "type": "integer"
    },
    "messages": {
      "items": {
        "anyOf": [
          {
            "$ref": "#/components/schemas/TextMessageResponse"
          },
          {
            "$ref": "#/components/schemas/ProgressMessageResponse"
          }
        ]
      },
      "title": "Messages",
      "type": "array"
    },
    "pinned": {
      "title": "Pinned",
      "type": "boolean"
    },
    "task_unread_status": {
      "anyOf": [
        {
          "enum": [
            "unread",
            "error"
          ],
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Task Unread Status"
    },
    "title": {
      "title": "Title",
      "type": "string"
    }
  },
  "required": [
    "id",
    "title",
    "pinned",
    "agent_id",
    "created_at",
    "messages"
  ],
  "title": "ChatDetailResponse",
  "type": "object"
}
```

### `ChatRequest`

One new text-chat turn.

```json
{
  "description": "One new text-chat turn.",
  "properties": {
    "agent_key": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Agent Key"
    },
    "chat_id": {
      "anyOf": [
        {
          "exclusiveMinimum": 0.0,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "title": "Chat Id"
    },
    "message": {
      "minLength": 1,
      "title": "Message",
      "type": "string"
    },
    "think_mode": {
      "anyOf": [
        {
          "type": "boolean"
        },
        {
          "type": "null"
        }
      ],
      "title": "Think Mode"
    }
  },
  "required": [
    "message"
  ],
  "title": "ChatRequest",
  "type": "object"
}
```

### `ChatSearchResponse`

The complete result set for one chat search query.

```json
{
  "description": "The complete result set for one chat search query.",
  "properties": {
    "results": {
      "items": {
        "$ref": "#/components/schemas/ChatSearchResultResponse"
      },
      "title": "Results",
      "type": "array"
    },
    "total": {
      "title": "Total",
      "type": "integer"
    }
  },
  "required": [
    "total",
    "results"
  ],
  "title": "ChatSearchResponse",
  "type": "object"
}
```

### `ChatSearchResultResponse`

One chat found by the local full-text search.

```json
{
  "description": "One chat found by the local full-text search.",
  "properties": {
    "chat_id": {
      "title": "Chat Id",
      "type": "integer"
    },
    "last_message_at": {
      "anyOf": [
        {
          "format": "date-time",
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Last Message At"
    },
    "snippet": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Snippet"
    },
    "title": {
      "title": "Title",
      "type": "string"
    }
  },
  "required": [
    "chat_id",
    "title"
  ],
  "title": "ChatSearchResultResponse",
  "type": "object"
}
```

### `ChatSummaryResponse`

One persistent chat for sidebar-style listings.

```json
{
  "description": "One persistent chat for sidebar-style listings.",
  "properties": {
    "agent_icon": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Agent Icon"
    },
    "agent_id": {
      "title": "Agent Id",
      "type": "integer"
    },
    "agent_key": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Agent Key"
    },
    "agent_name": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Agent Name"
    },
    "created_at": {
      "format": "date-time",
      "title": "Created At",
      "type": "string"
    },
    "id": {
      "title": "Id",
      "type": "integer"
    },
    "pinned": {
      "title": "Pinned",
      "type": "boolean"
    },
    "task_unread_status": {
      "anyOf": [
        {
          "enum": [
            "unread",
            "error"
          ],
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Task Unread Status"
    },
    "title": {
      "title": "Title",
      "type": "string"
    }
  },
  "required": [
    "id",
    "title",
    "pinned",
    "agent_id",
    "created_at"
  ],
  "title": "ChatSummaryResponse",
  "type": "object"
}
```

### `ConversationMessage`

One previous plain-text conversation message.

```json
{
  "description": "One previous plain-text conversation message.",
  "properties": {
    "content": {
      "minLength": 1,
      "title": "Content",
      "type": "string"
    },
    "role": {
      "enum": [
        "user",
        "assistant"
      ],
      "title": "Role",
      "type": "string"
    }
  },
  "required": [
    "role",
    "content"
  ],
  "title": "ConversationMessage",
  "type": "object"
}
```

### `HTTPValidationError`

```json
{
  "properties": {
    "detail": {
      "items": {
        "$ref": "#/components/schemas/ValidationError"
      },
      "title": "Detail",
      "type": "array"
    }
  },
  "title": "HTTPValidationError",
  "type": "object"
}
```

### `HealthResponse`

Backend readiness information.

```json
{
  "description": "Backend readiness information.",
  "properties": {
    "service": {
      "title": "Service",
      "type": "string"
    },
    "status": {
      "const": "ok",
      "default": "ok",
      "title": "Status",
      "type": "string"
    }
  },
  "required": [
    "service"
  ],
  "title": "HealthResponse",
  "type": "object"
}
```

### `LlmModelResponse`

One selectable configured LLM and its Ollama runtime model.

```json
{
  "description": "One selectable configured LLM and its Ollama runtime model.",
  "properties": {
    "key": {
      "title": "Key",
      "type": "string"
    },
    "model": {
      "title": "Model",
      "type": "string"
    }
  },
  "required": [
    "key",
    "model"
  ],
  "title": "LlmModelResponse",
  "type": "object"
}
```

### `LlmStatusResponse`

The active process-local LLM and the configured catalog.

```json
{
  "description": "The active process-local LLM and the configured catalog.",
  "properties": {
    "active_model": {
      "title": "Active Model",
      "type": "string"
    },
    "models": {
      "items": {
        "$ref": "#/components/schemas/LlmModelResponse"
      },
      "title": "Models",
      "type": "array"
    },
    "think_mode": {
      "anyOf": [
        {
          "type": "boolean"
        },
        {
          "type": "null"
        }
      ],
      "title": "Think Mode"
    },
    "think_support": {
      "title": "Think Support",
      "type": "boolean"
    }
  },
  "required": [
    "active_model",
    "models",
    "think_support",
    "think_mode"
  ],
  "title": "LlmStatusResponse",
  "type": "object"
}
```

### `LlmTextMessage`

One message passed directly to the configured text model.

```json
{
  "description": "One message passed directly to the configured text model.",
  "properties": {
    "content": {
      "minLength": 1,
      "title": "Content",
      "type": "string"
    },
    "role": {
      "enum": [
        "system",
        "user",
        "assistant"
      ],
      "title": "Role",
      "type": "string"
    }
  },
  "required": [
    "role",
    "content"
  ],
  "title": "LlmTextMessage",
  "type": "object"
}
```

### `LlmTextRequest`

Stateless non-streaming text inference request.

```json
{
  "description": "Stateless non-streaming text inference request.",
  "properties": {
    "messages": {
      "items": {
        "$ref": "#/components/schemas/LlmTextMessage"
      },
      "minItems": 1,
      "title": "Messages",
      "type": "array"
    },
    "think_mode": {
      "anyOf": [
        {
          "type": "boolean"
        },
        {
          "type": "null"
        }
      ],
      "title": "Think Mode"
    }
  },
  "required": [
    "messages"
  ],
  "title": "LlmTextRequest",
  "type": "object"
}
```

### `LlmTextResponse`

Stateless text inference result.

```json
{
  "description": "Stateless text inference result.",
  "properties": {
    "content": {
      "title": "Content",
      "type": "string"
    }
  },
  "required": [
    "content"
  ],
  "title": "LlmTextResponse",
  "type": "object"
}
```

### `LogRecord`

```json
{
  "properties": {
    "line": {
      "title": "Line",
      "type": "string"
    },
    "sequence": {
      "title": "Sequence",
      "type": "integer"
    }
  },
  "required": [
    "sequence",
    "line"
  ],
  "title": "LogRecord",
  "type": "object"
}
```

### `LogSnapshot`

```json
{
  "properties": {
    "records": {
      "items": {
        "$ref": "#/components/schemas/LogRecord"
      },
      "title": "Records",
      "type": "array"
    },
    "sequence": {
      "title": "Sequence",
      "type": "integer"
    }
  },
  "required": [
    "records",
    "sequence"
  ],
  "title": "LogSnapshot",
  "type": "object"
}
```

### `PendingAuthorizationRequestResponse`

```json
{
  "properties": {
    "context": {
      "title": "Context",
      "type": "string"
    },
    "default_expiry": {
      "title": "Default Expiry",
      "type": "integer"
    },
    "id": {
      "title": "Id",
      "type": "string"
    },
    "items": {
      "items": {
        "type": "string"
      },
      "title": "Items",
      "type": "array"
    },
    "key": {
      "title": "Key",
      "type": "string"
    },
    "source_label": {
      "title": "Source Label",
      "type": "string"
    },
    "validity_type": {
      "enum": [
        "permanent",
        "duration",
        "range"
      ],
      "title": "Validity Type",
      "type": "string"
    }
  },
  "required": [
    "id",
    "context",
    "key",
    "items",
    "validity_type",
    "default_expiry",
    "source_label"
  ],
  "title": "PendingAuthorizationRequestResponse",
  "type": "object"
}
```

### `ProactivePermissionGrantResponse`

```json
{
  "properties": {
    "expires_at": {
      "format": "date-time",
      "title": "Expires At",
      "type": "string"
    },
    "id": {
      "title": "Id",
      "type": "integer"
    }
  },
  "required": [
    "id",
    "expires_at"
  ],
  "title": "ProactivePermissionGrantResponse",
  "type": "object"
}
```

### `ProactivePermissionResponse`

```json
{
  "properties": {
    "context": {
      "title": "Context",
      "type": "string"
    },
    "default_expiry": {
      "title": "Default Expiry",
      "type": "integer"
    },
    "grant": {
      "anyOf": [
        {
          "$ref": "#/components/schemas/ProactivePermissionGrantResponse"
        },
        {
          "type": "null"
        }
      ]
    },
    "id": {
      "title": "Id",
      "type": "integer"
    },
    "key": {
      "title": "Key",
      "type": "string"
    },
    "read_only": {
      "default": false,
      "title": "Read Only",
      "type": "boolean"
    },
    "validity_type": {
      "enum": [
        "permanent",
        "duration",
        "range"
      ],
      "title": "Validity Type",
      "type": "string"
    }
  },
  "required": [
    "id",
    "context",
    "key",
    "validity_type",
    "default_expiry"
  ],
  "title": "ProactivePermissionResponse",
  "type": "object"
}
```

### `ProactivePermissionUpdateRequest`

```json
{
  "properties": {
    "expires_at": {
      "anyOf": [
        {
          "format": "date-time",
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Expires At"
    },
    "granted": {
      "default": true,
      "title": "Granted",
      "type": "boolean"
    }
  },
  "title": "ProactivePermissionUpdateRequest",
  "type": "object"
}
```

### `ProgressMessageResponse`

```json
{
  "properties": {
    "agent_id": {
      "anyOf": [
        {
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "title": "Agent Id"
    },
    "created_at": {
      "format": "date-time",
      "title": "Created At",
      "type": "string"
    },
    "id": {
      "title": "Id",
      "type": "integer"
    },
    "kind": {
      "const": "progress",
      "default": "progress",
      "title": "Kind",
      "type": "string"
    },
    "messages": {
      "items": {
        "type": "string"
      },
      "title": "Messages",
      "type": "array"
    },
    "source_task_id": {
      "anyOf": [
        {
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "title": "Source Task Id"
    },
    "source_task_name": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Source Task Name"
    },
    "updated_at": {
      "format": "date-time",
      "title": "Updated At",
      "type": "string"
    },
    "workflow_execution": {
      "$ref": "#/components/schemas/WorkflowExecutionResponse"
    }
  },
  "required": [
    "id",
    "created_at",
    "updated_at",
    "messages",
    "workflow_execution"
  ],
  "title": "ProgressMessageResponse",
  "type": "object"
}
```

### `RenameChatRequest`

Requested manual title for one persistent chat.

```json
{
  "description": "Requested manual title for one persistent chat.",
  "properties": {
    "title": {
      "maxLength": 200,
      "minLength": 1,
      "title": "Title",
      "type": "string"
    }
  },
  "required": [
    "title"
  ],
  "title": "RenameChatRequest",
  "type": "object"
}
```

### `ScheduledTaskRequest`

```json
{
  "properties": {
    "agent_id": {
      "title": "Agent Id",
      "type": "integer"
    },
    "chat_id": {
      "anyOf": [
        {
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "title": "Chat Id"
    },
    "enabled": {
      "default": true,
      "title": "Enabled",
      "type": "boolean"
    },
    "month_day": {
      "anyOf": [
        {
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "title": "Month Day"
    },
    "name": {
      "title": "Name",
      "type": "string"
    },
    "prompt": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Prompt"
    },
    "schedule_time": {
      "title": "Schedule Time",
      "type": "string"
    },
    "schedule_type": {
      "enum": [
        "daily",
        "weekly",
        "monthly"
      ],
      "title": "Schedule Type",
      "type": "string"
    },
    "task_type": {
      "enum": [
        "prompt",
        "workflow"
      ],
      "title": "Task Type",
      "type": "string"
    },
    "use_context": {
      "default": false,
      "title": "Use Context",
      "type": "boolean"
    },
    "weekdays": {
      "anyOf": [
        {
          "items": {
            "type": "integer"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "title": "Weekdays"
    },
    "workflow_key": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Workflow Key"
    },
    "workflow_payload": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "additionalProperties": true,
          "type": "object"
        },
        {
          "items": {},
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "title": "Workflow Payload"
    }
  },
  "required": [
    "name",
    "task_type",
    "agent_id",
    "schedule_type",
    "schedule_time"
  ],
  "title": "ScheduledTaskRequest",
  "type": "object"
}
```

### `ScheduledTaskResponse`

```json
{
  "properties": {
    "agent_id": {
      "title": "Agent Id",
      "type": "integer"
    },
    "chat_id": {
      "anyOf": [
        {
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "title": "Chat Id"
    },
    "enabled": {
      "default": true,
      "title": "Enabled",
      "type": "boolean"
    },
    "id": {
      "title": "Id",
      "type": "integer"
    },
    "last_execution_at": {
      "anyOf": [
        {
          "format": "date-time",
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Last Execution At"
    },
    "last_execution_status": {
      "anyOf": [
        {
          "enum": [
            "completed",
            "failed",
            "interrupted"
          ],
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Last Execution Status"
    },
    "month_day": {
      "anyOf": [
        {
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "title": "Month Day"
    },
    "name": {
      "title": "Name",
      "type": "string"
    },
    "next_execution_at": {
      "format": "date-time",
      "title": "Next Execution At",
      "type": "string"
    },
    "prompt": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Prompt"
    },
    "runtime_status": {
      "anyOf": [
        {
          "enum": [
            "queued",
            "running"
          ],
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Runtime Status"
    },
    "schedule_time": {
      "title": "Schedule Time",
      "type": "string"
    },
    "schedule_type": {
      "enum": [
        "daily",
        "weekly",
        "monthly"
      ],
      "title": "Schedule Type",
      "type": "string"
    },
    "task_type": {
      "enum": [
        "prompt",
        "workflow"
      ],
      "title": "Task Type",
      "type": "string"
    },
    "use_context": {
      "default": false,
      "title": "Use Context",
      "type": "boolean"
    },
    "weekdays": {
      "anyOf": [
        {
          "items": {
            "type": "integer"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "title": "Weekdays"
    },
    "workflow_key": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Workflow Key"
    },
    "workflow_payload": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "additionalProperties": true,
          "type": "object"
        },
        {
          "items": {},
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "title": "Workflow Payload"
    }
  },
  "required": [
    "name",
    "task_type",
    "agent_id",
    "schedule_type",
    "schedule_time",
    "id",
    "next_execution_at"
  ],
  "title": "ScheduledTaskResponse",
  "type": "object"
}
```

### `SetChatAgentRequest`

Assign a configured agent to an existing chat.

```json
{
  "description": "Assign a configured agent to an existing chat.",
  "properties": {
    "agent_key": {
      "minLength": 1,
      "title": "Agent Key",
      "type": "string"
    }
  },
  "required": [
    "agent_key"
  ],
  "title": "SetChatAgentRequest",
  "type": "object"
}
```

### `SetChatAgentResponse`

```json
{
  "properties": {
    "agent_key": {
      "title": "Agent Key",
      "type": "string"
    },
    "chat_id": {
      "title": "Chat Id",
      "type": "integer"
    }
  },
  "required": [
    "chat_id",
    "agent_key"
  ],
  "title": "SetChatAgentResponse",
  "type": "object"
}
```

### `SetChatPinnedRequest`

Requested pinned state for one persistent chat.

```json
{
  "description": "Requested pinned state for one persistent chat.",
  "properties": {
    "pinned": {
      "title": "Pinned",
      "type": "boolean"
    }
  },
  "required": [
    "pinned"
  ],
  "title": "SetChatPinnedRequest",
  "type": "object"
}
```

### `SetLlmRequest`

Requested configured LLM key.

```json
{
  "description": "Requested configured LLM key.",
  "properties": {
    "key": {
      "minLength": 1,
      "title": "Key",
      "type": "string"
    }
  },
  "required": [
    "key"
  ],
  "title": "SetLlmRequest",
  "type": "object"
}
```

### `TextMessageResponse`

```json
{
  "properties": {
    "agent_id": {
      "anyOf": [
        {
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "title": "Agent Id"
    },
    "attachments": {
      "items": {
        "$ref": "#/components/schemas/AttachmentResponse"
      },
      "title": "Attachments",
      "type": "array"
    },
    "content": {
      "title": "Content",
      "type": "string"
    },
    "created_at": {
      "format": "date-time",
      "title": "Created At",
      "type": "string"
    },
    "id": {
      "title": "Id",
      "type": "integer"
    },
    "kind": {
      "const": "text",
      "default": "text",
      "title": "Kind",
      "type": "string"
    },
    "role": {
      "enum": [
        "user",
        "assistant"
      ],
      "title": "Role",
      "type": "string"
    },
    "source_task_id": {
      "anyOf": [
        {
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "title": "Source Task Id"
    },
    "source_task_name": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Source Task Name"
    }
  },
  "required": [
    "id",
    "role",
    "content",
    "created_at"
  ],
  "title": "TextMessageResponse",
  "type": "object"
}
```

### `TtsPlaybackEndedRequest`

Identify the playback that has stopped in the frontend.

```json
{
  "description": "Identify the playback that has stopped in the frontend.",
  "properties": {
    "playback_id": {
      "minLength": 1,
      "title": "Playback Id",
      "type": "string"
    }
  },
  "required": [
    "playback_id"
  ],
  "title": "TtsPlaybackEndedRequest",
  "type": "object"
}
```

### `TtsRequest`

Plain text to synthesize as local speech.

```json
{
  "description": "Plain text to synthesize as local speech.",
  "properties": {
    "text": {
      "minLength": 1,
      "title": "Text",
      "type": "string"
    }
  },
  "required": [
    "text"
  ],
  "title": "TtsRequest",
  "type": "object"
}
```

### `UiAnimationResponse`

One configured animation of the effective companion.

```json
{
  "description": "One configured animation of the effective companion.",
  "properties": {
    "category": {
      "title": "Category",
      "type": "string"
    },
    "key": {
      "title": "Key",
      "type": "string"
    },
    "spriteSetUrl": {
      "title": "Spriteseturl",
      "type": "string"
    },
    "sprites": {
      "items": {
        "$ref": "#/components/schemas/UiSpriteRegionResponse"
      },
      "title": "Sprites",
      "type": "array"
    }
  },
  "required": [
    "key",
    "category",
    "spriteSetUrl",
    "sprites"
  ],
  "title": "UiAnimationResponse",
  "type": "object"
}
```

### `UiCompanionResponse`

Frontend rendering configuration for the effective companion.

```json
{
  "description": "Frontend rendering configuration for the effective companion.",
  "properties": {
    "animations": {
      "items": {
        "$ref": "#/components/schemas/UiAnimationResponse"
      },
      "title": "Animations",
      "type": "array"
    },
    "greetingAudioUrl": {
      "title": "Greetingaudiourl",
      "type": "string"
    },
    "standard": {
      "$ref": "#/components/schemas/UiStandardImageResponse"
    }
  },
  "required": [
    "greetingAudioUrl",
    "standard",
    "animations"
  ],
  "title": "UiCompanionResponse",
  "type": "object"
}
```

### `UiConfigResponse`

Configuration intentionally exposed to the frontend.

```json
{
  "description": "Configuration intentionally exposed to the frontend.",
  "properties": {
    "agentBearerToken": {
      "title": "Agentbearertoken",
      "type": "string"
    },
    "companion": {
      "$ref": "#/components/schemas/UiCompanionResponse"
    },
    "companionZoom": {
      "title": "Companionzoom",
      "type": "number"
    },
    "defaultAgentKey": {
      "title": "Defaultagentkey",
      "type": "string"
    },
    "name": {
      "title": "Name",
      "type": "string"
    }
  },
  "required": [
    "name",
    "agentBearerToken",
    "defaultAgentKey",
    "companionZoom",
    "companion"
  ],
  "title": "UiConfigResponse",
  "type": "object"
}
```

### `UiSpriteRegionResponse`

One rectangular sprite region exposed to the frontend.

```json
{
  "description": "One rectangular sprite region exposed to the frontend.",
  "properties": {
    "height": {
      "title": "Height",
      "type": "integer"
    },
    "width": {
      "title": "Width",
      "type": "integer"
    },
    "x": {
      "title": "X",
      "type": "integer"
    },
    "y": {
      "title": "Y",
      "type": "integer"
    }
  },
  "required": [
    "x",
    "y",
    "width",
    "height"
  ],
  "title": "UiSpriteRegionResponse",
  "type": "object"
}
```

### `UiStandardImageResponse`

Static base image of the effective companion.

```json
{
  "description": "Static base image of the effective companion.",
  "properties": {
    "key": {
      "const": "standard",
      "default": "standard",
      "title": "Key",
      "type": "string"
    },
    "url": {
      "title": "Url",
      "type": "string"
    }
  },
  "required": [
    "url"
  ],
  "title": "UiStandardImageResponse",
  "type": "object"
}
```

### `UserSettingsUpdateRequest`

Request payload for updating user settings.

```json
{
  "description": "Request payload for updating user settings.",
  "properties": {
    "companionZoom": {
      "anyOf": [
        {
          "maximum": 1.5,
          "minimum": 0.5,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "title": "Companionzoom"
    },
    "companion_zoom": {
      "anyOf": [
        {
          "maximum": 1.5,
          "minimum": 0.5,
          "type": "number"
        },
        {
          "type": "null"
        }
      ],
      "title": "Companion Zoom"
    }
  },
  "title": "UserSettingsUpdateRequest",
  "type": "object"
}
```

### `ValidationError`

```json
{
  "properties": {
    "ctx": {
      "title": "Context",
      "type": "object"
    },
    "input": {
      "title": "Input"
    },
    "loc": {
      "items": {
        "anyOf": [
          {
            "type": "string"
          },
          {
            "type": "integer"
          }
        ]
      },
      "title": "Location",
      "type": "array"
    },
    "msg": {
      "title": "Message",
      "type": "string"
    },
    "type": {
      "title": "Error Type",
      "type": "string"
    }
  },
  "required": [
    "loc",
    "msg",
    "type"
  ],
  "title": "ValidationError",
  "type": "object"
}
```

### `WorkflowAgentMessageRequest`

One assistant message emitted by a running workflow.

```json
{
  "description": "One assistant message emitted by a running workflow.",
  "properties": {
    "message": {
      "minLength": 1,
      "title": "Message",
      "type": "string"
    }
  },
  "required": [
    "message"
  ],
  "title": "WorkflowAgentMessageRequest",
  "type": "object"
}
```

### `WorkflowConfirmationRequest`

```json
{
  "properties": {
    "rows": {
      "title": "Rows"
    },
    "schema": {
      "title": "Schema"
    }
  },
  "required": [
    "schema",
    "rows"
  ],
  "title": "WorkflowConfirmationRequest",
  "type": "object"
}
```

### `WorkflowConfirmationResponse`

```json
{
  "properties": {
    "execution_id": {
      "title": "Execution Id",
      "type": "integer"
    },
    "id": {
      "title": "Id",
      "type": "string"
    },
    "rows": {
      "items": {
        "additionalProperties": true,
        "type": "object"
      },
      "title": "Rows",
      "type": "array"
    },
    "schema": {
      "additionalProperties": true,
      "title": "Schema",
      "type": "object"
    }
  },
  "required": [
    "id",
    "execution_id",
    "schema",
    "rows"
  ],
  "title": "WorkflowConfirmationResponse",
  "type": "object"
}
```

### `WorkflowConfirmationSubmitRequest`

```json
{
  "properties": {
    "rows": {
      "title": "Rows"
    }
  },
  "required": [
    "rows"
  ],
  "title": "WorkflowConfirmationSubmitRequest",
  "type": "object"
}
```

### `WorkflowExecutionResponse`

```json
{
  "properties": {
    "id": {
      "title": "Id",
      "type": "integer"
    },
    "state": {
      "enum": [
        "running",
        "pending",
        "completed",
        "failed",
        "aborted"
      ],
      "title": "State",
      "type": "string"
    },
    "workflow_key": {
      "title": "Workflow Key",
      "type": "string"
    }
  },
  "required": [
    "id",
    "workflow_key",
    "state"
  ],
  "title": "WorkflowExecutionResponse",
  "type": "object"
}
```

### `WorkflowRuntimeUpdateRequest`

```json
{
  "properties": {
    "progress_content": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "title": "Progress Content"
    },
    "state": {
      "anyOf": [
        {
          "enum": [
            "running",
            "pending",
            "completed",
            "failed",
            "aborted"
          ],
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "State"
    }
  },
  "title": "WorkflowRuntimeUpdateRequest",
  "type": "object"
}
```
