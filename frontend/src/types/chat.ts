import type { Attachment, WorkflowExecution } from "../services/backend";

export interface ChatSummary {
  id: number;
  title: string;
  model_key?: string | null;
  think_mode?: boolean | null;
  pinned: boolean;
  agent_id: number;
  agent_key?: string | null;
  agent_name: string | null;
  agent_icon?: string | null;
  created_at: string;
  task_unread_status?: "unread" | "error" | null;
}

export interface TextMessage {
  id: number;
  kind: "text";
  role: "user" | "assistant";
  content: string;
  agent_id?: number | null;
  created_at: string;
  attachments: Attachment[];
  source_task_name?: string | null;
}

export interface ProgressMessage {
  id: number;
  kind: "progress";
  agent_id?: number | null;
  created_at: string;
  updated_at: string;
  messages: string[];
  workflow_execution: WorkflowExecution;
  source_task_name?: string | null;
}

export interface ChatMessage {
  id?: number;
  kind?: "text" | "progress" | "audio";
  role: "user" | "assistant";
  content: string;
  agent_id?: number | null;
  created_at?: string;
  attachments?: Attachment[];
  progress_messages?: string[];
  workflow_execution?: WorkflowExecution;
  source_task_name?: string | null;
}
