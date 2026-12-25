import { save } from "@tauri-apps/plugin-dialog";
import { writeTextFile } from "@tauri-apps/plugin-fs";

import {
  getChat,
  type PersistentMessage,
} from "./backend";
import {
  findAgentById,
  loadAgents,
  type Agent,
} from "./agents";

export function buildChatMarkdown(
  messages: PersistentMessage[],
  fallbackName: string,
  agents?: Agent[],
): string {
  if (messages.length === 0) {
    return "";
  }

  const resolveName = (agentId?: number | null): string => {
    if (agentId !== null && agentId !== undefined) {
      if (agents) {
        const found = agents.find((a) => a.id === agentId);
        if (found?.name) return found.name;
      }
      const cached = findAgentById(agentId);
      if (cached?.name) return cached.name;
    }
    return fallbackName;
  };

  const sections = messages.map((message) => {
    if ("kind" in message && message.kind === "progress") {
      const agentName = resolveName(message.agent_id);
      return `### Assistant (${agentName})\n\n${message.messages.join("\n")}`;
    }
    if ("role" in message && message.role === "user") {
      return `# User\n\n${message.content}`;
    }
    const agentName = resolveName(message.agent_id);
    const content = "content" in message ? message.content : "";

    return `### Assistant (${agentName})\n\n${content}`;
  });

  return `${sections.join("\n---\n")}\n`;
}

export async function getChatMarkdown(
  chatId: number,
  fallbackName: string,
  getChatFn: typeof getChat = getChat,
  loadAgentsFn: () => Promise<Agent[]> = loadAgents,
): Promise<string> {
  let agents: Agent[] | undefined;
  try {
    agents = await loadAgentsFn();
  } catch {
    // Graceful fallback to cache or fallbackName
  }
  const chat = await getChatFn(chatId);
  return buildChatMarkdown(chat.messages, fallbackName, agents);
}

export function sanitizeChatExportFilename(
  title: string,
): string {
  const sanitized = title
    .replace(/[\u0000-\u001f<>:"/\\|?*]/g, "_")
    .replace(/[. ]+$/g, "")
    .trim();

  return `${sanitized || "chat"}.md`;
}

export interface ChatExportDependencies {
  getChat: typeof getChat;
  save: typeof save;
  writeTextFile: typeof writeTextFile;
  loadAgents?: () => Promise<Agent[]>;
}

const defaultChatExportDependencies: ChatExportDependencies = {
  getChat,
  save,
  writeTextFile,
  loadAgents,
};

export async function exportChatToMarkdown(
  chatId: number,
  fallbackName: string,
  dependencies: ChatExportDependencies = defaultChatExportDependencies,
): Promise<void> {
  const loadAgentsFn = dependencies.loadAgents ?? loadAgents;
  let agents: Agent[] | undefined;
  try {
    agents = await loadAgentsFn();
  } catch {
    // Graceful fallback
  }
  const chat = await dependencies.getChat(chatId);

  const filePath = await dependencies.save({
    defaultPath: sanitizeChatExportFilename(chat.title),
    filters: [
      {
        name: "Markdown",
        extensions: ["md"],
      },
    ],
  });

  if (filePath === null) {
    return;
  }

  await dependencies.writeTextFile(
    filePath,
    buildChatMarkdown(chat.messages, fallbackName, agents),
  );
}
