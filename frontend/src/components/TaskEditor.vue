<script setup lang="ts">
import type { Agent, ScheduledTaskInput } from "../services/backend";

defineProps<{ form: ScheduledTaskInput; agents: Agent[]; editing: boolean; error: string }>();
defineEmits<{ save: []; cancel: [] }>();
</script>
<template>
  <dialog open>
    <form @submit.prevent="$emit('save')">
      <h2>{{ editing ? "Task bearbeiten" : "Task anlegen" }}</h2>
      <p v-if="error" class="task-editor-error">{{ error }}</p>
      <label>Name <input v-model="form.name" required></label>
      <label>Agent <select v-model.number="form.agent_id" required><option v-for="agent in agents" :key="agent.id" :value="agent.id">{{ agent.name }}</option></select></label>
      <label>Typ <select v-model="form.task_type"><option value="prompt">Prompt</option><option value="workflow">Workflow</option></select></label>
      <label><input v-model="form.enabled" type="checkbox"> Aktiv</label>
      <label><input v-model="form.use_context" type="checkbox"> Mit Kontext</label>
      <label v-if="form.task_type === 'prompt'">Prompt <textarea v-model="form.prompt" required /></label>
      <template v-else><label>Workflow-Key <input v-model="form.workflow_key" required></label><label>JSON-Payload <textarea v-model="form.workflow_payload" required /></label></template>
      <label>Zeitplan <select v-model="form.schedule_type"><option value="daily">Daily</option><option value="weekly">Weekly</option><option value="monthly">Monthly</option></select></label>
      <label>Uhrzeit <input v-model="form.schedule_time" type="time" required></label>
      <fieldset v-if="form.schedule_type === 'weekly'"><legend>Wochentage</legend><label v-for="day in [[1,'Mo'],[2,'Di'],[3,'Mi'],[4,'Do'],[5,'Fr'],[6,'Sa'],[7,'So']]" :key="day[0]"><input type="checkbox" :value="day[0]" v-model="form.weekdays">{{ day[1] }}</label></fieldset>
      <label v-if="form.schedule_type === 'monthly'">Tag <input v-model.number="form.month_day" type="number" min="1" max="28" required></label>
      <footer><button type="button" @click="$emit('cancel')">Abbrechen</button><button type="submit">Speichern</button></footer>
    </form>
  </dialog>
</template>
<style scoped>form,footer{display:flex;gap:.5rem}form{flex-direction:column;min-width:24rem}label{display:grid;gap:.25rem}fieldset{display:flex;gap:.5rem}.task-editor-error{color:#a00}</style>
