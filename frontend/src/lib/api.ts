export const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    cache: "no-store",
  });
  if (!r.ok) throw new Error(`${init?.method || "GET"} ${path} failed: ${r.status}`);
  // Handle 204 No Content and non-JSON responses
  const ct = r.headers.get("content-type") || "";
  if (r.status === 204 || !ct.includes("application/json")) {
    return undefined as unknown as T;
  }
  return r.json();
}

export type Project = { id: number; title: string; client_requirements: string; status: string };
export type Task = {
  id: number;
  project_id: number;
  title: string;
  description: string;
  priority: "Low" | "Medium" | "High";
  order: number;
  status: "Backlog" | "InProgress" | "InQA" | "Done";
  assignee: "pm" | "architect" | "designer" | "developer" | "qa";
};

// Projects
export const listProjects = () => req<Project[]>(`/projects`);
export const createProject = (title: string, client_requirements: string) =>
  req<Project>(`/projects`, { method: "POST", body: JSON.stringify({ title, client_requirements }) });
export const deleteProject = (project_id: number) => req<void>(`/projects/${project_id}`, { method: "DELETE" });

// Tasks
export const listTasks = (project_id: number) => req<Task[]>(`/tasks?project_id=${project_id}`);
export const createTask = (payload: Partial<Task> & { project_id: number; title: string }) =>
  req<Task>(`/tasks`, { method: "POST", body: JSON.stringify(payload) });
export const patchTask = (id: number, patch: Partial<Task>) =>
  req<Task>(`/tasks/${id}`, { method: "PATCH", body: JSON.stringify(patch) });

// Runs
export type RunStartBody = { project_id: number; requirements: string; constraints?: any };
export type RunStartResponse = { run_id: string } & Record<string, any>;
export const startRun = (b: RunStartBody) => req<RunStartResponse>(`/runs/start`, { method: "POST", body: JSON.stringify(b) });
export const listRunsHistory = (project_id: number) => req<any[]>(`/runs/history?project_id=${project_id}`);
export const getRunDetail = (project_id: number, run_id: string) => req<any>(`/runs/${run_id}?project_id=${project_id}`);

// Artifacts
export const getManifest = (project_id: number, run_id: string) => req<any[]>(`/artifacts/projects/${project_id}/runs/${run_id}/manifest`);
export const zipUrl = (project_id: number, run_id: string) => `${API_BASE}/artifacts/projects/${project_id}/runs/${run_id}/zip`;

export const wsEventsUrl = (project_id: number) => `${API_BASE.replace(/^http/, "ws")}/ws/events?project_id=${project_id}`;

// Enhanced Workflow APIs
export const startEnhancedWorkflow = (project_id: number) =>
  req<any>(`/api/projects/${project_id}/workflow/start`, { method: "POST" });

export const getWorkflowStatus = (project_id: number) =>
  req<any>(`/api/projects/${project_id}/workflow/status`);

export const getActiveProject = () => req<any>(`/api/projects/active`);

export const stopWorkflow = (project_id: number) =>
  req<any>(`/api/projects/${project_id}/workflow/stop`, { method: "POST" });

// Clarification APIs
export const pmAskClarification = (project_id: number) =>
  req<any>(`/api/projects/${project_id}/clarification/ask`, { method: "POST" });

export const clientRespondClarification = (project_id: number, content: string) =>
  req<any>(`/api/projects/${project_id}/clarification/respond`, {
    method: "POST",
    body: JSON.stringify({ project_id, sender: "client", content })
  });

export const getClarificationMessages = (project_id: number) =>
  req<any[]>(`/api/projects/${project_id}/clarification/messages`);

export const finalizeClarification = (project_id: number) =>
  req<any>(`/api/projects/${project_id}/clarification/finalize`, { method: "POST" });

// Collaboration APIs
export const addTaskComment = (task_id: number, author_role: string, content: string, comment_type = "general") =>
  req<any>(`/api/tasks/${task_id}/comments`, {
    method: "POST",
    body: JSON.stringify({ task_id, author_role, content, comment_type })
  });

export const getTaskComments = (task_id: number) =>
  req<any[]>(`/api/tasks/${task_id}/comments`);

export const getCollaborationActivity = (project_id: number, limit = 50) =>
  req<any[]>(`/api/projects/${project_id}/collaboration/activity?limit=${limit}`);

// Delivery APIs
export const getDeliveryStatus = (project_id: number) =>
  req<any>(`/api/projects/${project_id}/delivery/status`);

export const prepareDelivery = (project_id: number) =>
  req<any>(`/api/projects/${project_id}/delivery/prepare`, { method: "POST" });
