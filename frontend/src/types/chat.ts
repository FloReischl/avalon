import type { Attachment, WorkflowExecution } from "../services/backend";

export interface ChatSummary {
  id: number;
  title: string;
  pinned: boolean;
  agent_id: number;
  agent_key?: string | null;
  agent_name: string | null;
  agent_icon?: string | null;
  created_at: string;
}

export interface ChatMessage {
  id?: number;
  kind?: "text" | "progress" | "audio";
  role: "user" | "assistant";
  content: string;
  created_at?: string;
  attachments?: Attachment[];
  progress_messages?: string[];
  workflow_execution?: WorkflowExecution;
}
