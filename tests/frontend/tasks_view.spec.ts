// @vitest-environment jsdom
import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";
import TasksView from "../../frontend/src/components/TasksView.vue";

const mocks = vi.hoisted(() => {
  const tasks = [{ id: 1, name: "Report", task_type: "prompt", agent_id: 1, prompt: "Hi", workflow_key: null, workflow_payload: null, use_context: false, schedule_type: "daily", schedule_time: "09:00", weekdays: null, month_day: null, enabled: true, chat_id: null, last_execution_at: "2026-10-28T09:00:00", last_execution_status: "completed", next_execution_at: "2026-10-29T09:00:00", runtime_status: null }] as const;
  return { tasks, getTasks: vi.fn(async () => tasks), getAgents: vi.fn(async () => [{ id: 1, name: "Agent" }]), saveTask: vi.fn(), executeTask: vi.fn(), deleteTask: vi.fn() };
});
const { tasks, getTasks, getAgents, saveTask, executeTask, deleteTask } = mocks;
vi.mock("../../frontend/src/services/backend", () => mocks);

async function view() { const wrapper = mount(TasksView); await flushPromises(); return wrapper; }
afterEach(() => { vi.clearAllMocks(); });

describe("TasksView", () => {
  it("displays system tasks read-only while allowing manual execution", async () => {
    getTasks.mockResolvedValueOnce([{ ...tasks[0], task_type: "system", name: "Chat Summary" }]);
    const wrapper = await view();
    const row = wrapper.find("tbody tr");
    expect(row.text()).toContain("System");
    for (const label of ["Bearbeiten", "Deaktivieren", "Löschen"]) {
      expect(row.findAll("button").find((button) => button.text() === label)?.attributes("disabled")).toBeDefined();
    }
    const run = row.findAll("button").find((button) => button.text() === "Jetzt ausführen")!;
    expect(run.attributes("disabled")).toBeUndefined();
    await run.trigger("click");
    expect(executeTask).toHaveBeenCalledWith(1);
    wrapper.unmount();
  });
  it("opens a new editor with a weekly multi-select and monthly bounds", async () => {
    const wrapper = await view(); await wrapper.get('[data-testid="new-task"]').trigger("click");
    expect(wrapper.find("dialog").exists()).toBe(true);
    await wrapper.findAll("select")[2].setValue("weekly");
    const days = wrapper.findAll('fieldset input[type="checkbox"]');
    expect(days).toHaveLength(7); await days[0].setValue(true); await days[2].setValue(true);
    await wrapper.findAll("select")[2].setValue("monthly");
    expect(wrapper.get('input[type="number"]').attributes("min")).toBe("1");
    expect(wrapper.get('input[type="number"]').attributes("max")).toBe("28");
    wrapper.unmount();
  });

  it("runs an idle task and disables execution and deletion while it is running", async () => {
    const wrapper = await view();
    getTasks.mockResolvedValueOnce([{ ...tasks[0], runtime_status: "running" }]);
    await wrapper.findAll("button").filter((button) => button.text() === "Jetzt ausführen")[0].trigger("click");
    await flushPromises();
    expect(executeTask).toHaveBeenCalledWith(1);
    await wrapper.find('[data-testid="new-task"]').trigger("click");
    await wrapper.findAll("button").filter((button) => button.text() === "Abbrechen")[0].trigger("click");
    expect(wrapper.findAll("button").filter((button) => button.text() === "Jetzt ausführen")[0].attributes("disabled")).toBeDefined();
    expect(wrapper.findAll("button").filter((button) => button.text() === "Löschen")[0].attributes("disabled")).toBeDefined();
    wrapper.unmount();
  });

  it("switches prompt/workflow fields, preserves an open editor, shows backend validation, and closes after save", async () => {
    const wrapper = await view(); await wrapper.get("button").trigger("click");
    await wrapper.findAll("select")[1].setValue("workflow");
    expect(wrapper.text()).toContain("Workflow-Key");
    await wrapper.findAll("button").filter((button) => button.text() === "Deaktivieren")[0].trigger("click");
    expect(wrapper.find("dialog").exists()).toBe(true);
    saveTask.mockRejectedValueOnce(new Error("Ungültige Konfiguration"));
    await wrapper.get("form").trigger("submit.prevent"); await flushPromises();
    expect(wrapper.text()).toContain("Ungültige Konfiguration");
    saveTask.mockResolvedValueOnce(tasks[0]);
    await wrapper.get("form").trigger("submit.prevent"); await flushPromises();
    expect(wrapper.find("dialog").exists()).toBe(false);
    expect(wrapper.text()).toContain("Letzte:"); expect(wrapper.text()).toContain("Nächste:");
    wrapper.unmount();
  });
});
