import apiClient from "./client";

export async function listChatSessionsRequest() {
  return (await apiClient.get("/chat/sessions")).data;
}

export async function createChatSessionRequest(title = "New Chat") {
  return (await apiClient.post("/chat/sessions", { title })).data;
}

export async function deleteChatSessionRequest(id) {
  return (await apiClient.delete(`/chat/sessions/${id}`)).data;
}

export async function listChatMessagesRequest(sessionId) {
  return (await apiClient.get(`/chat/sessions/${sessionId}/messages`)).data;
}

export async function sendChatMessageRequest(sessionId, content) {
  return (
    await apiClient.post(
      `/chat/sessions/${sessionId}/messages`,
      { content },
      { timeout: 30000 }
    )
  ).data;
}
