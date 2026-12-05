import apiClient from "./client";

export async function updateProfileRequest(payload) {
  const response = await apiClient.put("/users/me", payload);
  return response.data;
}

export async function changePasswordRequest(payload) {
  const response = await apiClient.put("/users/me/password", payload);
  return response.data;
}

export async function deleteAccountRequest(password) {
  const response = await apiClient.delete("/users/me", {
    data: { password },
  });
  return response.data;
}

export async function getPreferencesRequest() {
  const response = await apiClient.get("/preferences");
  return response.data;
}

export async function updatePreferencesRequest(payload) {
  const response = await apiClient.put("/preferences", payload);
  return response.data;
}

export async function getDashboardRequest() {
  const response = await apiClient.get("/dashboard");
  return response.data;
}
