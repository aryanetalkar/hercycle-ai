import apiClient from "./client";

export async function getInsightsRequest() {
  return (await apiClient.get("/insights")).data;
}

export async function listRemindersRequest() {
  return (await apiClient.get("/reminders")).data;
}
export async function createReminderRequest(payload) {
  return (await apiClient.post("/reminders", payload)).data;
}
export async function updateReminderRequest(id, payload) {
  return (await apiClient.put(`/reminders/${id}`, payload)).data;
}
export async function deleteReminderRequest(id) {
  return (await apiClient.delete(`/reminders/${id}`)).data;
}
export async function dismissReminderRequest(id) {
  return (await apiClient.post(`/reminders/${id}/dismiss`)).data;
}

export async function getNotificationsRequest() {
  return (await apiClient.get("/notifications")).data;
}

export async function exportMyDataRequest() {
  return (await apiClient.get("/users/me/export")).data;
}

export async function deleteMyRecordsRequest(categories) {
  return (await apiClient.delete("/users/me/records", { data: { categories } })).data;
}
