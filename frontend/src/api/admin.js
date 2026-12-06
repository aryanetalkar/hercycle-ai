import apiClient from "./client";

export async function listDocumentsRequest() {
  return (await apiClient.get("/admin/documents")).data;
}

export async function uploadDocumentRequest(formData) {
  return (
    await apiClient.post("/admin/documents", formData, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 60000,
    })
  ).data;
}

export async function reindexDocumentRequest(id) {
  return (await apiClient.post(`/admin/documents/${id}/reindex`, {}, { timeout: 60000 })).data;
}

export async function deleteDocumentRequest(id) {
  return (await apiClient.delete(`/admin/documents/${id}`)).data;
}

export async function retrievalTestRequest(question) {
  return (await apiClient.post("/admin/retrieval-test", { question }, { timeout: 30000 })).data;
}
