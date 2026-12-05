import apiClient from "./client";

export async function listSymptomsRequest(params = {}) {
  return (await apiClient.get("/symptoms", { params })).data;
}
export async function createSymptomRequest(payload) {
  return (await apiClient.post("/symptoms", payload)).data;
}
export async function updateSymptomRequest(id, payload) {
  return (await apiClient.put(`/symptoms/${id}`, payload)).data;
}
export async function deleteSymptomRequest(id) {
  return (await apiClient.delete(`/symptoms/${id}`)).data;
}

export async function listMoodsRequest(params = {}) {
  return (await apiClient.get("/moods", { params })).data;
}
export async function createMoodRequest(payload) {
  return (await apiClient.post("/moods", payload)).data;
}
export async function updateMoodRequest(id, payload) {
  return (await apiClient.put(`/moods/${id}`, payload)).data;
}
export async function deleteMoodRequest(id) {
  return (await apiClient.delete(`/moods/${id}`)).data;
}

export async function listJournalRequest(params = {}) {
  return (await apiClient.get("/journal", { params })).data;
}
export async function createJournalRequest(payload) {
  return (await apiClient.post("/journal", payload)).data;
}
export async function updateJournalRequest(id, payload) {
  return (await apiClient.put(`/journal/${id}`, payload)).data;
}
export async function deleteJournalRequest(id) {
  return (await apiClient.delete(`/journal/${id}`)).data;
}
