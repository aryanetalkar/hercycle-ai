import apiClient from "./client";

export async function listEducationRequest(params = {}) {
  return (await apiClient.get("/education", { params })).data;
}

export async function getEducationArticleRequest(slug) {
  return (await apiClient.get(`/education/${encodeURIComponent(slug)}`)).data;
}
