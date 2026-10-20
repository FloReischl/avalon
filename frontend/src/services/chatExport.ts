import { save } from "@tauri-apps/plugin-dialog";
import { writeTextFile } from "@tauri-apps/plugin-fs";

import {
  getChat,
  type PersistentMessage,
} from "./backend";

export function buildChatMarkdown(
  messages: PersistentMessage[],
  avatarName: string,
): string {
  if (messages.length === 0) {
    return "";
  }

  const sections = messages.map((message) => {
    if ("kind" in message && message.kind === "progress") {
      return `# ${avatarName}\n\n${message.messages.join("\n")}`;
    }
    const role = "role" in message && message.role === "user"
      ? "User"
      : avatarName;
    const content = "content" in message ? message.content : "";

    return `# ${role}\n\n${content}`;
  });

  return `${sections.join("\n---\n")}\n`;
}

export async function getChatMarkdown(
  chatId: number,
  avatarName: string,
  getChatFn: typeof getChat = getChat,
): Promise<string> {
  const chat = await getChatFn(chatId);
  return buildChatMarkdown(chat.messages, avatarName);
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

interface ChatExportDependencies {
  getChat: typeof getChat;
  save: typeof save;
  writeTextFile: typeof writeTextFile;
}

const defaultChatExportDependencies: ChatExportDependencies = {
  getChat,
  save,
  writeTextFile,
};

export async function exportChatToMarkdown(
  chatId: number,
  avatarName: string,
  dependencies: ChatExportDependencies = defaultChatExportDependencies,
): Promise<void> {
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
    buildChatMarkdown(chat.messages, avatarName),
  );
}