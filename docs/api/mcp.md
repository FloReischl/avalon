# MCP Tools

> Generated from the registered MCP tools. Do not edit manually.

## Tools

### `content.create-audio`

Create MP3 audio from text content.

**Input schema**

```json
{
  "properties": {
    "content": {
      "title": "Content",
      "type": "string"
    },
    "output_file": {
      "title": "Output File",
      "type": "string"
    },
    "voice": {
      "default": "default",
      "enum": [
        "default",
        "bubbie",
        "gabriele",
        "josie",
        "ember",
        "fast",
        "podcast",
        "carina"
      ],
      "title": "Voice",
      "type": "string"
    }
  },
  "required": [
    "content",
    "output_file"
  ],
  "title": "create_audioArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "properties": {
    "result": {
      "title": "Result",
      "type": "null"
    }
  },
  "required": [
    "result"
  ],
  "title": "create_audioOutput",
  "type": "object"
}
```

### `fetch_tool_call_result`

Read a bounded section of a stored result by its ID.

**Input schema**

```json
{
  "properties": {
    "id": {
      "title": "Id",
      "type": "string"
    },
    "max_characters": {
      "default": 10000,
      "exclusiveMinimum": 0,
      "title": "Max Characters",
      "type": "integer"
    },
    "offset_characters": {
      "default": 0,
      "minimum": 0,
      "title": "Offset Characters",
      "type": "integer"
    }
  },
  "required": [
    "id"
  ],
  "title": "fetch_tool_call_resultArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "properties": {
    "content": {
      "title": "Content",
      "type": "string"
    },
    "has_more": {
      "title": "Has More",
      "type": "boolean"
    },
    "next_offset": {
      "title": "Next Offset",
      "type": "integer"
    },
    "offset_characters": {
      "title": "Offset Characters",
      "type": "integer"
    },
    "returned_characters": {
      "title": "Returned Characters",
      "type": "integer"
    },
    "total_length": {
      "title": "Total Length",
      "type": "integer"
    }
  },
  "required": [
    "content",
    "total_length",
    "offset_characters",
    "returned_characters",
    "has_more",
    "next_offset"
  ],
  "title": "ToolCallResultPage",
  "type": "object"
}
```

### `file.copy`

**Input schema**

```json
{
  "properties": {
    "destination": {
      "title": "Destination",
      "type": "string"
    },
    "source": {
      "title": "Source",
      "type": "string"
    }
  },
  "required": [
    "source",
    "destination"
  ],
  "title": "copyArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "properties": {
    "result": {
      "title": "Result",
      "type": "null"
    }
  },
  "required": [
    "result"
  ],
  "title": "copyOutput",
  "type": "object"
}
```

### `mail.create_categories`

**Input schema**

```json
{
  "properties": {
    "categories": {
      "items": {
        "type": "string"
      },
      "title": "Categories",
      "type": "array"
    }
  },
  "required": [
    "categories"
  ],
  "title": "create_categoriesArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "properties": {
    "result": {
      "title": "Result",
      "type": "null"
    }
  },
  "required": [
    "result"
  ],
  "title": "create_categoriesOutput",
  "type": "object"
}
```

### `mail.get_attachment`

Get one mail attachment as Base64-encoded binary content.

**Input schema**

```json
{
  "properties": {
    "attachment_id": {
      "title": "Attachment Id",
      "type": "string"
    },
    "message_id": {
      "title": "Message Id",
      "type": "string"
    }
  },
  "required": [
    "message_id",
    "attachment_id"
  ],
  "title": "get_attachmentArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "properties": {
    "content_base64": {
      "title": "Content Base64",
      "type": "string"
    },
    "file_name": {
      "title": "File Name",
      "type": "string"
    },
    "mime_type": {
      "title": "Mime Type",
      "type": "string"
    }
  },
  "required": [
    "file_name",
    "mime_type",
    "content_base64"
  ],
  "title": "MailAttachmentResponse",
  "type": "object"
}
```

### `mail.get_categories`

**Input schema**

```json
{
  "properties": {},
  "title": "get_categoriesArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "properties": {
    "result": {
      "items": {
        "type": "string"
      },
      "title": "Result",
      "type": "array"
    }
  },
  "required": [
    "result"
  ],
  "title": "get_categoriesOutput",
  "type": "object"
}
```

### `mail.get_mail`

Get one mail with its preferred body, as LLM-friendly plaintext by default.

**Input schema**

```json
{
  "properties": {
    "as_text": {
      "default": true,
      "title": "As Text",
      "type": "boolean"
    },
    "message_id": {
      "title": "Message Id",
      "type": "string"
    }
  },
  "required": [
    "message_id"
  ],
  "title": "get_mailArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "$defs": {
    "MailAttachment": {
      "properties": {
        "id": {
          "title": "Id",
          "type": "string"
        },
        "mime_type": {
          "title": "Mime Type",
          "type": "string"
        },
        "name": {
          "title": "Name",
          "type": "string"
        }
      },
      "required": [
        "name",
        "id",
        "mime_type"
      ],
      "title": "MailAttachment",
      "type": "object"
    },
    "MailSender": {
      "properties": {
        "email_address": {
          "title": "Email Address",
          "type": "string"
        },
        "name": {
          "title": "Name",
          "type": "string"
        }
      },
      "required": [
        "name",
        "email_address"
      ],
      "title": "MailSender",
      "type": "object"
    }
  },
  "properties": {
    "attachments": {
      "items": {
        "$ref": "#/$defs/MailAttachment"
      },
      "title": "Attachments",
      "type": "array"
    },
    "body_content": {
      "title": "Body Content",
      "type": "string"
    },
    "body_mime_type": {
      "title": "Body Mime Type",
      "type": "string"
    },
    "internal_date": {
      "format": "date-time",
      "title": "Internal Date",
      "type": "string"
    },
    "is_read": {
      "title": "Is Read",
      "type": "boolean"
    },
    "message_id": {
      "title": "Message Id",
      "type": "string"
    },
    "sender": {
      "$ref": "#/$defs/MailSender"
    },
    "subject": {
      "title": "Subject",
      "type": "string"
    },
    "thread_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Thread Id"
    }
  },
  "required": [
    "message_id",
    "is_read",
    "internal_date",
    "subject",
    "sender",
    "thread_id",
    "body_mime_type",
    "body_content",
    "attachments"
  ],
  "title": "Mail",
  "type": "object"
}
```

### `mail.get_messages`

**Input schema**

```json
{
  "properties": {
    "before": {
      "anyOf": [
        {
          "format": "date-time",
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Before"
    },
    "category": {
      "title": "Category",
      "type": "string"
    },
    "since": {
      "anyOf": [
        {
          "format": "date-time",
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Since"
    }
  },
  "required": [
    "category"
  ],
  "title": "get_messagesArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "$defs": {
    "MailMessage": {
      "properties": {
        "internal_date": {
          "format": "date-time",
          "title": "Internal Date",
          "type": "string"
        },
        "is_read": {
          "title": "Is Read",
          "type": "boolean"
        },
        "message_id": {
          "title": "Message Id",
          "type": "string"
        },
        "sender": {
          "title": "Sender",
          "type": "string"
        },
        "subject": {
          "title": "Subject",
          "type": "string"
        },
        "thread_id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "title": "Thread Id"
        }
      },
      "required": [
        "message_id",
        "thread_id",
        "internal_date",
        "subject",
        "sender",
        "is_read"
      ],
      "title": "MailMessage",
      "type": "object"
    }
  },
  "properties": {
    "result": {
      "items": {
        "$ref": "#/$defs/MailMessage"
      },
      "title": "Result",
      "type": "array"
    }
  },
  "required": [
    "result"
  ],
  "title": "get_messagesOutput",
  "type": "object"
}
```

### `mail.get_messages_by_thread`

**Input schema**

```json
{
  "properties": {
    "thread_id": {
      "title": "Thread Id",
      "type": "string"
    }
  },
  "required": [
    "thread_id"
  ],
  "title": "get_messages_by_threadArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "$defs": {
    "MailMessage": {
      "properties": {
        "internal_date": {
          "format": "date-time",
          "title": "Internal Date",
          "type": "string"
        },
        "is_read": {
          "title": "Is Read",
          "type": "boolean"
        },
        "message_id": {
          "title": "Message Id",
          "type": "string"
        },
        "sender": {
          "title": "Sender",
          "type": "string"
        },
        "subject": {
          "title": "Subject",
          "type": "string"
        },
        "thread_id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "title": "Thread Id"
        }
      },
      "required": [
        "message_id",
        "thread_id",
        "internal_date",
        "subject",
        "sender",
        "is_read"
      ],
      "title": "MailMessage",
      "type": "object"
    }
  },
  "properties": {
    "result": {
      "items": {
        "$ref": "#/$defs/MailMessage"
      },
      "title": "Result",
      "type": "array"
    }
  },
  "required": [
    "result"
  ],
  "title": "get_messages_by_threadOutput",
  "type": "object"
}
```

### `mail.get_provider_stats`

**Input schema**

```json
{
  "properties": {},
  "title": "get_provider_statsArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "properties": {
    "all_messages_count": {
      "title": "All Messages Count",
      "type": "integer"
    },
    "inbox_messages_count": {
      "title": "Inbox Messages Count",
      "type": "integer"
    },
    "inbox_unread_count": {
      "title": "Inbox Unread Count",
      "type": "integer"
    },
    "newest_message_date": {
      "anyOf": [
        {
          "format": "date-time",
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Newest Message Date"
    },
    "oldest_inbox_message_date": {
      "anyOf": [
        {
          "format": "date-time",
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Oldest Inbox Message Date"
    },
    "oldest_message_date": {
      "anyOf": [
        {
          "format": "date-time",
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Oldest Message Date"
    }
  },
  "required": [
    "all_messages_count",
    "inbox_messages_count",
    "inbox_unread_count",
    "oldest_message_date",
    "newest_message_date",
    "oldest_inbox_message_date"
  ],
  "title": "MailProviderStats",
  "type": "object"
}
```

### `mail.set_categories`

**Input schema**

```json
{
  "properties": {
    "archive": {
      "default": false,
      "title": "Archive",
      "type": "boolean"
    },
    "categories": {
      "items": {
        "type": "string"
      },
      "title": "Categories",
      "type": "array"
    },
    "mark_unread": {
      "anyOf": [
        {
          "type": "boolean"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Mark Unread"
    },
    "message_id": {
      "title": "Message Id",
      "type": "string"
    }
  },
  "required": [
    "message_id",
    "categories"
  ],
  "title": "set_categoriesArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "properties": {
    "result": {
      "title": "Result",
      "type": "null"
    }
  },
  "required": [
    "result"
  ],
  "title": "set_categoriesOutput",
  "type": "object"
}
```

### `mail.set_categories_batch`

**Input schema**

```json
{
  "$defs": {
    "BatchCategoryItem": {
      "properties": {
        "archive": {
          "default": false,
          "title": "Archive",
          "type": "boolean"
        },
        "categories": {
          "items": {
            "type": "string"
          },
          "title": "Categories",
          "type": "array"
        },
        "mark_unread": {
          "anyOf": [
            {
              "type": "boolean"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Mark Unread"
        },
        "message_id": {
          "title": "Message Id",
          "type": "string"
        }
      },
      "required": [
        "message_id",
        "categories"
      ],
      "title": "BatchCategoryItem",
      "type": "object"
    }
  },
  "properties": {
    "items": {
      "items": {
        "$ref": "#/$defs/BatchCategoryItem"
      },
      "title": "Items",
      "type": "array"
    }
  },
  "required": [
    "items"
  ],
  "title": "set_categories_batchArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "properties": {
    "result": {
      "title": "Result",
      "type": "null"
    }
  },
  "required": [
    "result"
  ],
  "title": "set_categories_batchOutput",
  "type": "object"
}
```

### `mail.set_provider`

**Input schema**

```json
{
  "properties": {
    "provider": {
      "enum": [
        "gmail",
        "mailbox"
      ],
      "title": "Provider",
      "type": "string"
    }
  },
  "required": [
    "provider"
  ],
  "title": "set_providerArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "properties": {
    "result": {
      "title": "Result",
      "type": "null"
    }
  },
  "required": [
    "result"
  ],
  "title": "set_providerOutput",
  "type": "object"
}
```

### `mail.unset_categories`

**Input schema**

```json
{
  "properties": {
    "categories": {
      "items": {
        "type": "string"
      },
      "title": "Categories",
      "type": "array"
    },
    "message_id": {
      "title": "Message Id",
      "type": "string"
    }
  },
  "required": [
    "message_id",
    "categories"
  ],
  "title": "unset_categoriesArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "properties": {
    "result": {
      "title": "Result",
      "type": "null"
    }
  },
  "required": [
    "result"
  ],
  "title": "unset_categoriesOutput",
  "type": "object"
}
```

### `memories.forget_memory`

Permanently delete one persistent memory of the current agent.

**Input schema**

```json
{
  "properties": {
    "id": {
      "title": "Id",
      "type": "integer"
    }
  },
  "required": [
    "id"
  ],
  "title": "forget_memoryArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "description": "Confirmation of a deleted persistent memory.",
  "properties": {
    "deleted": {
      "title": "Deleted",
      "type": "boolean"
    },
    "id": {
      "title": "Id",
      "type": "integer"
    }
  },
  "required": [
    "id",
    "deleted"
  ],
  "title": "MemoryDeletionResponse",
  "type": "object"
}
```

### `memories.save_memory`

Store a new persistent memory for the current agent.

**Input schema**

```json
{
  "properties": {
    "category": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Category"
    },
    "content": {
      "title": "Content",
      "type": "string"
    },
    "tags": {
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
      "default": null,
      "title": "Tags"
    }
  },
  "required": [
    "content"
  ],
  "title": "save_memoryArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "description": "Persistent memory data exposed through MCP.",
  "properties": {
    "category": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Category"
    },
    "content": {
      "title": "Content",
      "type": "string"
    },
    "created_at": {
      "title": "Created At",
      "type": "string"
    },
    "id": {
      "title": "Id",
      "type": "integer"
    },
    "tags": {
      "items": {
        "type": "string"
      },
      "title": "Tags",
      "type": "array"
    },
    "updated_at": {
      "title": "Updated At",
      "type": "string"
    }
  },
  "required": [
    "id",
    "content",
    "category",
    "tags",
    "created_at",
    "updated_at"
  ],
  "title": "MemoryResponse",
  "type": "object"
}
```

### `memories.search_memories`

Find semantically relevant persistent memories for the current agent.

**Input schema**

```json
{
  "properties": {
    "category": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Category"
    },
    "query": {
      "title": "Query",
      "type": "string"
    },
    "tags": {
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
      "default": null,
      "title": "Tags"
    }
  },
  "required": [
    "query"
  ],
  "title": "search_memoriesArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "$defs": {
    "MemorySearchResult": {
      "description": "Persistent memory data together with its semantic similarity.",
      "properties": {
        "category": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "title": "Category"
        },
        "content": {
          "title": "Content",
          "type": "string"
        },
        "created_at": {
          "title": "Created At",
          "type": "string"
        },
        "id": {
          "title": "Id",
          "type": "integer"
        },
        "similarity": {
          "title": "Similarity",
          "type": "number"
        },
        "tags": {
          "items": {
            "type": "string"
          },
          "title": "Tags",
          "type": "array"
        },
        "updated_at": {
          "title": "Updated At",
          "type": "string"
        }
      },
      "required": [
        "id",
        "content",
        "category",
        "tags",
        "created_at",
        "updated_at",
        "similarity"
      ],
      "title": "MemorySearchResult",
      "type": "object"
    }
  },
  "description": "The memory search response envelope.",
  "properties": {
    "memories": {
      "items": {
        "$ref": "#/$defs/MemorySearchResult"
      },
      "title": "Memories",
      "type": "array"
    }
  },
  "required": [
    "memories"
  ],
  "title": "MemorySearchResponse",
  "type": "object"
}
```

### `memories.update_memory`

Replace a memory's content and optionally replace its metadata.

**Input schema**

```json
{
  "properties": {
    "category": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Category"
    },
    "content": {
      "title": "Content",
      "type": "string"
    },
    "id": {
      "title": "Id",
      "type": "integer"
    },
    "tags": {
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
      "default": null,
      "title": "Tags"
    }
  },
  "required": [
    "id",
    "content"
  ],
  "title": "update_memoryArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "description": "Persistent memory data exposed through MCP.",
  "properties": {
    "category": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Category"
    },
    "content": {
      "title": "Content",
      "type": "string"
    },
    "created_at": {
      "title": "Created At",
      "type": "string"
    },
    "id": {
      "title": "Id",
      "type": "integer"
    },
    "tags": {
      "items": {
        "type": "string"
      },
      "title": "Tags",
      "type": "array"
    },
    "updated_at": {
      "title": "Updated At",
      "type": "string"
    }
  },
  "required": [
    "id",
    "content",
    "category",
    "tags",
    "created_at",
    "updated_at"
  ],
  "title": "MemoryResponse",
  "type": "object"
}
```

### `music.play_tracks`

Play the supplied track IDs in their given order.

**Input schema**

```json
{
  "properties": {
    "track_ids": {
      "items": {
        "type": "integer"
      },
      "title": "Track Ids",
      "type": "array"
    }
  },
  "required": [
    "track_ids"
  ],
  "title": "play_tracksArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "properties": {
    "result": {
      "title": "Result",
      "type": "null"
    }
  },
  "required": [
    "result"
  ],
  "title": "play_tracksOutput",
  "type": "object"
}
```

### `news.ai_fetch`

Extract the full content of current-news articles through Tavily.

**Input schema**

```json
{
  "properties": {
    "query": {
      "title": "Query",
      "type": "string"
    },
    "urls": {
      "items": {
        "type": "string"
      },
      "title": "Urls",
      "type": "array"
    }
  },
  "required": [
    "urls",
    "query"
  ],
  "title": "news_get_contentArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "$defs": {
    "NewsContentResponse": {
      "description": "Extracted content of one news article.",
      "properties": {
        "content": {
          "title": "Content",
          "type": "string"
        },
        "url": {
          "title": "Url",
          "type": "string"
        }
      },
      "required": [
        "url",
        "content"
      ],
      "title": "NewsContentResponse",
      "type": "object"
    }
  },
  "properties": {
    "result": {
      "items": {
        "$ref": "#/$defs/NewsContentResponse"
      },
      "title": "Result",
      "type": "array"
    }
  },
  "required": [
    "result"
  ],
  "title": "news_get_contentOutput",
  "type": "object"
}
```

### `news.ai_search`

Search current news through Tavily.

**Input schema**

```json
{
  "properties": {
    "days": {
      "default": 1,
      "title": "Days",
      "type": "integer"
    },
    "max_results": {
      "default": 10,
      "title": "Max Results",
      "type": "integer"
    },
    "query": {
      "title": "Query",
      "type": "string"
    }
  },
  "required": [
    "query"
  ],
  "title": "news_searchArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "$defs": {
    "NewsSearchResult": {
      "description": "One Tavily news search result.",
      "properties": {
        "published_date": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "title": "Published Date"
        },
        "score": {
          "title": "Score",
          "type": "number"
        },
        "snippet": {
          "title": "Snippet",
          "type": "string"
        },
        "title": {
          "title": "Title",
          "type": "string"
        },
        "url": {
          "title": "Url",
          "type": "string"
        }
      },
      "required": [
        "title",
        "url",
        "snippet",
        "published_date",
        "score"
      ],
      "title": "NewsSearchResult",
      "type": "object"
    }
  },
  "properties": {
    "result": {
      "items": {
        "$ref": "#/$defs/NewsSearchResult"
      },
      "title": "Result",
      "type": "array"
    }
  },
  "required": [
    "result"
  ],
  "title": "news_searchOutput",
  "type": "object"
}
```

### `recall_memory`

Search prior Avalon conversations when the user refers to past discussions,
        decisions, their hardware, projects, configurations or personal preferences
        absent from the current conversation. Do not call for general knowledge or
        small talk. Describe the information to retrieve in natural language.


**Input schema**

```json
{
  "properties": {
    "days_back": {
      "default": 100,
      "minimum": -1,
      "title": "Days Back",
      "type": "integer"
    },
    "max_results": {
      "default": 5,
      "minimum": 1,
      "title": "Max Results",
      "type": "integer"
    },
    "query": {
      "title": "Query",
      "type": "string"
    }
  },
  "required": [
    "query"
  ],
  "title": "recall_memoryArguments",
  "type": "object"
}
```

### `web.ai_fetch`

Extract web content as Markdown through Tavily.

**Input schema**

```json
{
  "properties": {
    "query": {
      "title": "Query",
      "type": "string"
    },
    "urls": {
      "items": {
        "type": "string"
      },
      "title": "Urls",
      "type": "array"
    }
  },
  "required": [
    "urls",
    "query"
  ],
  "title": "ai_fetchArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "$defs": {
    "AiWebContentResponse": {
      "description": "Extracted content of one web resource.",
      "properties": {
        "content": {
          "title": "Content",
          "type": "string"
        },
        "id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Id"
        },
        "notice": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Notice"
        },
        "truncated": {
          "default": false,
          "title": "Truncated",
          "type": "boolean"
        },
        "url": {
          "title": "Url",
          "type": "string"
        }
      },
      "required": [
        "url",
        "content"
      ],
      "title": "AiWebContentResponse",
      "type": "object"
    }
  },
  "properties": {
    "result": {
      "items": {
        "$ref": "#/$defs/AiWebContentResponse"
      },
      "title": "Result",
      "type": "array"
    }
  },
  "required": [
    "result"
  ],
  "title": "ai_fetchOutput",
  "type": "object"
}
```

### `web.ai_search`

Search the web through Tavily, optionally including or excluding domains.

**Input schema**

```json
{
  "properties": {
    "exclude_domains": {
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
      "default": null,
      "title": "Exclude Domains"
    },
    "include_domains": {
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
      "default": null,
      "title": "Include Domains"
    },
    "max_results": {
      "default": 10,
      "title": "Max Results",
      "type": "integer"
    },
    "query": {
      "title": "Query",
      "type": "string"
    }
  },
  "required": [
    "query"
  ],
  "title": "ai_searchArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "$defs": {
    "AiWebSearchResult": {
      "description": "One Tavily general web search result.",
      "properties": {
        "id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Id"
        },
        "published_date": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "title": "Published Date"
        },
        "score": {
          "title": "Score",
          "type": "number"
        },
        "snippet": {
          "title": "Snippet",
          "type": "string"
        },
        "title": {
          "title": "Title",
          "type": "string"
        },
        "url": {
          "title": "Url",
          "type": "string"
        }
      },
      "required": [
        "title",
        "url",
        "snippet",
        "published_date",
        "score"
      ],
      "title": "AiWebSearchResult",
      "type": "object"
    }
  },
  "description": "AI search invocation and its individual results.",
  "properties": {
    "id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Id"
    },
    "query": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Query"
    },
    "result": {
      "items": {
        "$ref": "#/$defs/AiWebSearchResult"
      },
      "title": "Result",
      "type": "array"
    },
    "result_ids": {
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
      "default": null,
      "title": "Result Ids"
    },
    "timestamp": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Timestamp"
    },
    "tool": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Tool"
    }
  },
  "required": [
    "result"
  ],
  "title": "AiWebSearchResponse",
  "type": "object"
}
```

### `web.httpx_fetch`

Fetch a web page or plain-text URL and return its extracted text, limited to 10,000 characters.

**Input schema**

```json
{
  "properties": {
    "url": {
      "title": "Url",
      "type": "string"
    }
  },
  "required": [
    "url"
  ],
  "title": "get_contentArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "description": "Extracted textual content of one web resource.",
  "properties": {
    "content": {
      "title": "Content",
      "type": "string"
    },
    "id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Id"
    },
    "notice": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Notice"
    },
    "truncated": {
      "title": "Truncated",
      "type": "boolean"
    },
    "url": {
      "title": "Url",
      "type": "string"
    }
  },
  "required": [
    "url",
    "content",
    "truncated"
  ],
  "title": "WebContentResponse",
  "type": "object"
}
```

### `web.serp_search`

Search DuckDuckGo for web pages or news articles. Returns titles, URLs, and snippets.

**Input schema**

```json
{
  "properties": {
    "keywords": {
      "title": "Keywords",
      "type": "string"
    },
    "mode": {
      "default": "text",
      "enum": [
        "text",
        "news"
      ],
      "title": "Mode",
      "type": "string"
    },
    "timelimit": {
      "anyOf": [
        {
          "enum": [
            "d",
            "w",
            "m"
          ],
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Timelimit"
    },
    "unseen": {
      "default": false,
      "title": "Unseen",
      "type": "boolean"
    },
    "max_results": {
      "default": 5,
      "title": "Max Results",
      "type": "integer"
    },
    "region": {
      "default": "us-en",
      "title": "Region",
      "type": "string"
    }
  },
  "required": [
    "keywords"
  ],
  "title": "searchArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "$defs": {
    "WebSearchResult": {
      "additionalProperties": {
        "type": "string"
      },
      "description": "One normalized DuckDuckGo search result.",
      "properties": {
        "id": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null,
          "title": "Id"
        },
        "snippet": {
          "title": "Snippet",
          "type": "string"
        },
        "title": {
          "title": "Title",
          "type": "string"
        },
        "url": {
          "title": "Url",
          "type": "string"
        }
      },
      "required": [
        "title",
        "url",
        "snippet"
      ],
      "title": "WebSearchResult",
      "type": "object"
    }
  },
  "description": "Search invocation and its individual results.",
  "properties": {
    "id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Id"
    },
    "query": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Query"
    },
    "result": {
      "items": {
        "$ref": "#/$defs/WebSearchResult"
      },
      "title": "Result",
      "type": "array"
    },
    "result_ids": {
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
      "default": null,
      "title": "Result Ids"
    },
    "timestamp": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Timestamp"
    },
    "tool": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Tool"
    }
  },
  "required": [
    "result"
  ],
  "title": "WebSearchResponse",
  "type": "object"
}
```

### `workflow.execute`

Execute one registered workflow with a JSON payload.

**Input schema**

```json
{
  "$defs": {
    "JsonValue": {}
  },
  "properties": {
    "payload": {
      "$ref": "#/$defs/JsonValue"
    },
    "workflow_key": {
      "title": "Workflow Key",
      "type": "string"
    }
  },
  "required": [
    "workflow_key",
    "payload"
  ],
  "title": "executeArguments",
  "type": "object"
}
```

**Output schema**

```json
{
  "description": "Identifier of a started workflow execution.",
  "properties": {
    "workflow_execution_id": {
      "title": "Workflow Execution Id",
      "type": "integer"
    }
  },
  "required": [
    "workflow_execution_id"
  ],
  "title": "WorkflowExecutionResponse",
  "type": "object"
}
```
