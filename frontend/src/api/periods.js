import apiClient from "./client";

export async function listPeriodsRequest(params = {}) {
  const response = await apiClient.get("/periods", { params });
  return response.data;
}

export async function createPeriodRequest(payload) {
  const response = await apiClient.post("/periods", payload);
  return response.data;
}

export async function updatePeriodRequest(id, payload) {
  const response = await apiClient.put(`/periods/${id}`, payload);
  return response.data;
}

export async function deletePeriodRequest(id) {
  const response = await apiClient.delete(`/periods/${id}`);
  return response.data;
}

export async function getPeriodStatsRequest() {
  const response = await apiClient.get("/periods/stats");
  return response.data;
}

export async function getPeriodPredictionRequest() {
  const response = await apiClient.get("/periods/prediction");
  return response.data;
}

export async function getCalendarMonthRequest(month) {
  const response = await apiClient.get("/calendar", {
    params: month ? { month } : {},
  });
  return response.data;
}
