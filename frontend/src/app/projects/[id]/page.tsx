"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import type { Edge, Node } from "reactflow";
import {
  listTasks,
  createTask,
  patchTask,
  startRun,
  listRunsHistory,
  getRunDetail,
  getManifest,
  zipUrl,
  wsEventsUrl,
  type Task,
  API_BASE,
  // Enhanced workflow APIs
  startEnhancedWorkflow,
  getWorkflowStatus,
  getActiveProject,
  stopWorkflow,
  pmAskClarification,
  clientRespondClarification,
  getClarificationMessages,
  finalizeClarification,
  getTaskComments,
  addTaskComment,
  getCollaborationActivity,
  getDeliveryStatus,
  prepareDelivery
} from "@/lib/api";
import { useParams } from "next/navigation";

const ReactFlowCanvas = dynamic(() => import("@/components/ReactFlowCanvas"), { ssr: false });

const STATUSES: Task["status"][] = ["Backlog", "InProgress", "InQA", "Done"];
const STATUS_LABEL: Record<Task["status"], string> = { Backlog: "Backlog", InProgress: "In Progress", InQA: "In QA", Done: "Done" };

type ClarificationMessage = {
  id: number;
  sender: "pm" | "client";
  content: string;
  created_at: string;
};

type TaskComment = {
  id: number;
  author_role: string;
  content: string;
  comment_type: string;
  created_at: string;
};

export default function ProjectDetailPage() {
  const params = useParams<{ id: string }>();
  const projectId = Number(params?.id);

  // Existing state
  const [tasks, setTasks] = useState<Task[]>([]);
  const [editingTask, setEditingTask] = useState<Task | null>(null);
  const [requirements, setRequirements] = useState("");
  const [constraintsText, setConstraintsText] = useState("");
  const [runs, setRuns] = useState<any[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [runDetail, setRunDetail] = useState<any | null>(null);
  const [manifest, setManifest] = useState<any[]>([]);

  // Enhanced workflow state
  const [workflowStatus, setWorkflowStatus] = useState<any>(null);
  const [activeProject, setActiveProject] = useState<any>(null);
  const [clarificationMessages, setClarificationMessages] = useState<ClarificationMessage[]>([]);
  const [clientResponse, setClientResponse] = useState("");
  const [selectedTaskForComments, setSelectedTaskForComments] = useState<number | null>(null);
  const [taskComments, setTaskComments] = useState<TaskComment[]>([]);
  const [collaborationActivity, setCollaborationActivity] = useState<any[]>([]);
  const [deliveryStatus, setDeliveryStatus] = useState<any>(null);

  // Existing refs and state
  const wsRef = useRef<WebSocket | null>(null);
  const [liveEvents, setLiveEvents] = useState<any[]>([]);
  const dragTaskRef = useRef<Task | null>(null);

  // Load functions
  const loadTasks = useCallback(async () => {
    try {
      const taskData = await listTasks(projectId);
      setTasks(taskData);
    } catch (e) {
      console.error("Failed to load tasks:", e);
    }
  }, [projectId]);

  const loadWorkflowStatus = useCallback(async () => {
    try {
      const status = await getWorkflowStatus(projectId);
      setWorkflowStatus(status);
    } catch (e) {
      console.error("Failed to load workflow status:", e);
    }
  }, [projectId]);

  const loadActiveProject = useCallback(async () => {
    try {
      const active = await getActiveProject();
      setActiveProject(active);
    } catch (e) {
      console.error("Failed to load active project:", e);
    }
  }, []);

  const loadClarificationMessages = useCallback(async () => {
    try {
      const messages = await getClarificationMessages(projectId);
      setClarificationMessages(messages);
    } catch (e) {
      console.error("Failed to load clarification messages:", e);
    }
  }, [projectId]);

  const loadCollaborationActivity = useCallback(async () => {
    try {
      const activity = await getCollaborationActivity(projectId);
      setCollaborationActivity(activity);
    } catch (e) {
      console.error("Failed to load collaboration activity:", e);
    }
  }, [projectId]);

  const loadDeliveryStatus = useCallback(async () => {
    try {
      const status = await getDeliveryStatus(projectId);
      setDeliveryStatus(status);
    } catch (e) {
      console.error("Failed to load delivery status:", e);
    }
  }, [projectId]);

  const loadRuns = useCallback(async () => { setRuns(await listRunsHistory(projectId)); }, [projectId]);
  const loadRunDetailAndManifest = useCallback(async (run_id: string) => {
    const d = await getRunDetail(projectId, run_id); setRunDetail(d);
    try { setManifest(await getManifest(projectId, run_id)); } catch { setManifest([]); }
  }, [projectId]);

  // Load all data on mount
  useEffect(() => {
    loadTasks();
    loadWorkflowStatus();
    loadActiveProject();
    loadClarificationMessages();
    loadCollaborationActivity();
    loadDeliveryStatus();
    loadRuns();

    const interval = setInterval(() => {
      loadTasks();
      loadWorkflowStatus();
      loadActiveProject();
      loadCollaborationActivity();
    }, 5000);

    return () => clearInterval(interval);
  }, [loadTasks, loadWorkflowStatus, loadActiveProject, loadClarificationMessages, loadCollaborationActivity, loadDeliveryStatus, loadRuns]);

  // WebSocket connection
  const connectWS = useCallback(() => {
    if (wsRef.current) return;
    const ws = new WebSocket(wsEventsUrl(projectId));
    wsRef.current = ws;
    ws.onclose = () => { wsRef.current = null; };
    ws.onmessage = (msg) => {
      try {
        const data = JSON.parse(msg.data);
        if (data?.project_id !== projectId) return;
        setLiveEvents((prev) => [...prev, data]);
        
        // Reload data on relevant events
        if (data.event_type === "RUN_COMPLETED" ||
            data.event_type === "DEV_COMPLETED" ||
            data.event_type.startsWith("QA_") ||
            data.event_type.includes("CLARIFICATION") ||
            data.event_type.includes("TASK") ||
            data.event_type.includes("WORKFLOW")) {
          loadTasks();
          loadWorkflowStatus();
          loadCollaborationActivity();
          if (data.event_type === "CLARIFICATION_ANALYSIS") {
            loadClarificationMessages();
          }
          const rid = data?.payload?.run_id;
          if (rid) loadRunDetailAndManifest(rid);
        }
      } catch {}
    };
  }, [projectId, loadTasks, loadWorkflowStatus, loadCollaborationActivity, loadClarificationMessages, loadRunDetailAndManifest]);

  // Enhanced workflow actions
  const startEnhancedWorkflowAction = async () => {
    try {
      await startEnhancedWorkflow(projectId);
      loadWorkflowStatus();
      loadActiveProject();
      connectWS();
    } catch (e: any) {
      alert(`Failed to start workflow: ${e.message || e}`);
    }
  };

  const stopWorkflowAction = async () => {
    try {
      await stopWorkflow(projectId);
      loadWorkflowStatus();
      loadActiveProject();
    } catch (e: any) {
      alert(`Failed to stop workflow: ${e.message || e}`);
    }
  };

  const askClarification = async () => {
    try {
      await pmAskClarification(projectId);
      loadWorkflowStatus();
      loadClarificationMessages();
    } catch (e: any) {
      alert(`Failed to ask clarification: ${e.message || e}`);
    }
  };

  const respondToClarification = async () => {
    if (!clientResponse.trim()) return;
    try {
      await clientRespondClarification(projectId, clientResponse);
      setClientResponse("");
      loadClarificationMessages();
      loadWorkflowStatus();
    } catch (e: any) {
      alert(`Failed to respond: ${e.message || e}`);
    }
  };

  const finalizeProject = async () => {
    try {
      await finalizeClarification(projectId);
      loadWorkflowStatus();
    } catch (e: any) {
      alert(`Failed to finalize: ${e.message || e}`);
    }
  };

  const loadTaskComments = async (taskId: number) => {
    try {
      const comments = await getTaskComments(taskId);
      setTaskComments(comments);
      setSelectedTaskForComments(taskId);
    } catch (e) {
      console.error("Failed to load task comments:", e);
    }
  };

  const prepareProjectDelivery = async () => {
    try {
      const result = await prepareDelivery(projectId);
      loadDeliveryStatus();
      alert("Project is ready for delivery!");
    } catch (e: any) {
      alert(`Failed to prepare delivery: ${e.message || e}`);
    }
  };

  const onCreateTask = async () => {
    const title = prompt("Task title?")?.trim(); if (!title) return;
    const t = await createTask({ project_id: projectId, title, description: "", priority: "Medium", status: "Backlog", order: 0, assignee: "developer" });
    await loadTasks(); setEditingTask(t);
  };

  const onSaveTask = async (t: Task) => { await patchTask(t.id, t); setEditingTask(null); await loadTasks(); };

  const onDragStart = (task: Task) => (e: React.DragEvent) => { dragTaskRef.current = task; e.dataTransfer.setData("text/plain", String(task.id)); };
  const onDropTo = (status: Task["status"]) => async (e: React.DragEvent) => { e.preventDefault(); const t = dragTaskRef.current; dragTaskRef.current = null; if (!t || t.status === status) return; await patchTask(t.id, { status }); await loadTasks(); };
  const allowDrop = (e: React.DragEvent) => e.preventDefault();

  const startPipeline = async () => { const constraints = safeJson(constraintsText); const res = await startRun({ project_id: projectId, requirements, constraints }); setSelectedRunId(res.run_id); await loadRuns(); await loadRunDetailAndManifest(res.run_id); connectWS(); };
  const selectRun = async (rid: string) => { setSelectedRunId(rid); await loadRunDetailAndManifest(rid); };

  const tasksByStatus = useMemo(() => {
    const g: Record<string, Task[]> = {}; STATUSES.forEach((s) => (g[s] = []));
    for (const t of tasks) g[t.status].push(t);
    for (const s of STATUSES) g[s].sort((a, b) => a.order - b.order || a.id - b.id);
    return g as Record<Task["status"], Task[]>;
  }, [tasks]);

  const nodes: Node[] = useMemo(() => {
    const currentPhase = workflowStatus?.current_phase || "clarification";
    const mk = (id: string, label: string, x: number, active: boolean): Node => ({
      id,
      position: { x, y: 0 },
      data: { label: `${label}${active ? " (active)" : ""}` },
      style: {
        padding: 12,
        borderRadius: 8,
        border: `2px solid ${active ? "#22c55e" : "#64748b"}`,
        background: active ? "#dcfce7" : "#f8fafc"
      }
    });
    return [
      mk("clarification", "PM Clarification", 0, currentPhase === "clarification"),
      mk("planning", "Planning", 150, currentPhase === "planning"),
      mk("architecture", "Architecture", 300, currentPhase === "architecture"),
      mk("design", "Design", 450, currentPhase === "design"),
      mk("development", "Development", 600, currentPhase === "development"),
      mk("qa", "QA", 750, currentPhase === "qa"),
      mk("delivery", "Delivery", 900, currentPhase === "delivery")
    ];
  }, [workflowStatus]);

  const edges: Edge[] = useMemo(() => [
    { id: "e1", source: "clarification", target: "planning", animated: true },
    { id: "e2", source: "planning", target: "architecture", animated: true },
    { id: "e3", source: "architecture", target: "design", animated: true },
    { id: "e4", source: "design", target: "development", animated: true },
    { id: "e5", source: "development", target: "qa", animated: true },
    { id: "e6", source: "qa", target: "delivery", animated: true }
  ], []);

  // Helper function
  const isProjectBlocked = activeProject?.active_project && activeProject.active_project.id !== projectId;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold">Project #{projectId}</h1>
        <div className="flex space-x-2">
          <a href="/projects" className="text-sm underline">← Projects</a>
          {workflowStatus?.is_active && (
            <span className="bg-green-100 text-green-800 px-2 py-1 rounded text-sm">Active</span>
          )}
          {isProjectBlocked && (
            <span className="bg-red-100 text-red-800 px-2 py-1 rounded text-sm">
              Blocked (Project #{activeProject.active_project.id} active)
            </span>
          )}
        </div>
      </div>

      {/* Project Status Card */}
      {workflowStatus && (
        <div className="bg-white rounded-lg shadow p-4">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-semibold">Project Status</h2>
            {deliveryStatus?.is_deliverable && (
              <span className="bg-blue-100 text-blue-800 px-2 py-1 rounded text-sm">Ready for Delivery</span>
            )}
          </div>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4 text-sm">
            <div>
              <div className="text-gray-600">Status</div>
              <div className="font-medium">{workflowStatus.status}</div>
            </div>
            <div>
              <div className="text-gray-600">Current Phase</div>
              <div className="font-medium capitalize">{workflowStatus.current_phase}</div>
            </div>
            <div>
              <div className="text-gray-600">Progress</div>
              <div className="font-medium">{workflowStatus.progress_percentage}%</div>
            </div>
            <div>
              <div className="text-gray-600">Tasks</div>
              <div className="font-medium">{workflowStatus.task_statistics?.done || 0}/{workflowStatus.task_statistics?.total || 0}</div>
            </div>
          </div>
        </div>
      )}

      {/* Enhanced Workflow Control */}
      <div className="bg-white rounded-lg shadow p-4">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-semibold">Multi-Agent Workflow</h2>
          <div className="space-x-2">
            {!workflowStatus?.is_active && !isProjectBlocked && (
              <button
                onClick={startEnhancedWorkflowAction}
                className="bg-green-600 hover:bg-green-700 text-white rounded px-4 py-2"
              >
                Start Enhanced Workflow
              </button>
            )}
            {workflowStatus?.is_active && (
              <button
                onClick={stopWorkflowAction}
                className="bg-red-600 hover:bg-red-700 text-white rounded px-4 py-2"
              >
                Emergency Stop
              </button>
            )}
            {workflowStatus?.current_phase === "clarification" && (
              <button
                onClick={askClarification}
                className="bg-blue-600 hover:bg-blue-700 text-white rounded px-4 py-2"
              >
                Ask PM for Clarification
              </button>
            )}
            {deliveryStatus?.is_deliverable && (
              <button
                onClick={prepareProjectDelivery}
                className="bg-purple-600 hover:bg-purple-700 text-white rounded px-4 py-2"
              >
                Prepare Delivery
              </button>
            )}
          </div>
        </div>
        
        {/* Agent Flow Visualization */}
        <div className="h-32 border rounded">
          <ReactFlowCanvas nodes={nodes} edges={edges} />
        </div>
      </div>

      {/* PM-Client Clarification */}
      {clarificationMessages.length > 0 && (
        <div className="bg-white rounded-lg shadow p-4">
          <h2 className="font-semibold mb-4">PM-Client Discussion</h2>
          <div className="space-y-3 max-h-64 overflow-auto">
            {clarificationMessages.map((msg) => (
              <div key={msg.id} className={`p-3 rounded ${msg.sender === 'pm' ? 'bg-blue-50' : 'bg-gray-50'}`}>
                <div className="text-sm text-gray-600 mb-1">
                  {msg.sender === 'pm' ? '🤵 PM (Sarah)' : '👤 Client'} • {new Date(msg.created_at).toLocaleTimeString()}
                </div>
                <div className="text-sm whitespace-pre-wrap">{msg.content}</div>
              </div>
            ))}
          </div>
          {workflowStatus?.current_phase === "clarification" && clarificationMessages.some(m => m.sender === 'pm') && (
            <div className="mt-4">
              <textarea
                value={clientResponse}
                onChange={(e) => setClientResponse(e.target.value)}
                placeholder="Your response to PM's questions..."
                className="w-full h-20 border rounded px-3 py-2"
              />
              <div className="mt-2 space-x-2">
                <button
                  onClick={respondToClarification}
                  disabled={!clientResponse.trim()}
                  className="bg-green-600 hover:bg-green-700 text-white rounded px-4 py-2 disabled:opacity-50"
                >
                  Send Response
                </button>
                <button
                  onClick={finalizeProject}
                  className="bg-blue-600 hover:bg-blue-700 text-white rounded px-4 py-2"
                >
                  Finalize & Start Project
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Kanban Board - Enhanced */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        {STATUSES.map((status) => (
          <div key={status} onDragOver={allowDrop} onDrop={onDropTo(status)} className="bg-white rounded-lg shadow p-3">
            <div className="font-semibold mb-2 flex items-center justify-between">
              <span>{STATUS_LABEL[status]}</span>
              <span className="text-sm bg-gray-100 rounded px-2 py-1">{tasksByStatus[status].length}</span>
            </div>
            <div className="space-y-2">
              {tasksByStatus[status].map((t) => (
                <div key={t.id} draggable onDragStart={onDragStart(t)} className="border rounded p-2 cursor-move bg-slate-50 hover:bg-slate-100">
                  <div className="font-medium text-sm flex items-center justify-between">
                    <span onClick={() => setEditingTask(t)} className="cursor-pointer">{t.title}</span>
                    <button
                      onClick={() => loadTaskComments(t.id)}
                      className="text-blue-600 hover:text-blue-800 text-xs"
                    >
                      💬
                    </button>
                  </div>
                  <div className="text-xs text-slate-500">{t.assignee} • {t.priority}</div>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
      <div><button onClick={onCreateTask} className="text-sm px-3 py-1 border rounded hover:bg-slate-100">+ New Task</button></div>

      {/* Task Comments Modal */}
      {selectedTaskForComments && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-6 max-w-2xl w-full max-h-96 overflow-auto">
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-semibold">Task Comments</h3>
              <button onClick={() => setSelectedTaskForComments(null)} className="text-gray-500 hover:text-gray-700">×</button>
            </div>
            <div className="space-y-3">
              {taskComments.map((comment) => (
                <div key={comment.id} className="border-l-4 border-blue-200 pl-3">
                  <div className="text-sm text-gray-600 mb-1">
                    {comment.author_role.toUpperCase()} • {new Date(comment.created_at).toLocaleString()}
                    {comment.comment_type !== 'general' && (
                      <span className="ml-2 bg-gray-100 px-2 py-1 rounded text-xs">{comment.comment_type}</span>
                    )}
                  </div>
                  <div className="text-sm whitespace-pre-wrap">{comment.content}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {editingTask && (<TaskEditor task={editingTask} onChange={setEditingTask} onSave={onSaveTask} onCancel={() => setEditingTask(null)} />)}

      {/* Team Collaboration Activity */}
      <div className="bg-white rounded-lg shadow p-4">
        <h2 className="font-semibold mb-2">Team Collaboration</h2>
        <div className="max-h-64 overflow-auto space-y-2 text-sm">
          {collaborationActivity.slice(0, 10).map((activity, idx) => (
            <div key={idx} className="border-l-2 border-blue-200 pl-2">
              <div className="text-xs text-gray-500">{activity.agent} • {new Date(activity.created_at).toLocaleTimeString()}</div>
              <div className="text-sm">{activity.content?.slice(0, 100) || "No content"}...</div>
            </div>
          ))}
          {collaborationActivity.length === 0 && (
            <div className="text-gray-500 text-sm">No collaboration activity yet. Start the enhanced workflow to see team interactions.</div>
          )}
        </div>
      </div>

      {/* Legacy Run Starter (keeping for compatibility) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-lg shadow p-4 space-y-3">
          <h2 className="font-semibold">Legacy Pipeline (For Testing)</h2>
          <label className="text-sm">Requirements</label>
          <textarea value={requirements} onChange={(e) => setRequirements(e.target.value)} className="border rounded px-3 py-2 w-full h-24" />
          <label className="text-sm">Constraints (JSON)</label>
          <textarea value={constraintsText} onChange={(e) => setConstraintsText(e.target.value)} className="border rounded px-3 py-2 w-full h-24" />
          <div className="space-x-2">
            <button onClick={startPipeline} disabled={!requirements.trim()} className="bg-blue-600 hover:bg-blue-700 text-white rounded px-4 py-2 disabled:opacity-50">Start Legacy</button>
            <button onClick={connectWS} className="px-3 py-2 border rounded hover:bg-slate-100">Connect Live</button>
          </div>
        </div>
        
        {/* Legacy sections */}
        <div className="bg-white rounded-lg shadow p-4">
          <div className="flex items-center justify-between mb-2">
            <h2 className="font-semibold">Legacy Runs</h2>
            <button onClick={loadRuns} className="text-sm px-3 py-1 border rounded hover:bg-slate-100">Refresh</button>
          </div>
          {runs.length === 0 ? (
            <div className="text-sm text-slate-500">No legacy runs yet.</div>
          ) : (
            <div className="max-h-64 overflow-auto border rounded text-sm">
              <table className="w-full">
                <thead className="bg-slate-100"><tr><th className="text-left p-2">Run ID</th><th className="text-left p-2">Status</th><th className="text-left p-2">Started</th></tr></thead>
                <tbody>
                  {runs.map((r) => (
                    <tr key={r.run_id} className="border-t hover:bg-slate-50">
                      <td className="p-2"><button onClick={() => selectRun(r.run_id)} className={`underline ${selectedRunId === r.run_id ? "text-blue-600" : ""}`}>{r.run_id.slice(0,8)}...</button></td>
                      <td className="p-2">{r.status}</td>
                      <td className="p-2">{r.started_at || ""}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {/* Event Timeline */}
      <div className="bg-white rounded-lg shadow p-4">
        <h2 className="font-semibold mb-2">Event Timeline</h2>
        <div className="max-h-64 overflow-auto border rounded text-sm">
          <table className="w-full">
            <thead className="bg-slate-100"><tr><th className="text-left p-2">Time</th><th className="text-left p-2">Agent</th><th className="text-left p-2">Type</th><th className="text-left p-2">Payload</th></tr></thead>
            <tbody>
              {(runDetail?.events || []).concat(liveEvents || []).map((e: any) => (
                <tr key={`${e.id}-${e.timestamp}`} className="border-t align-top">
                  <td className="p-2 whitespace-nowrap">{e.timestamp || ""}</td>
                  <td className="p-2 whitespace-nowrap">{e.agent}</td>
                  <td className="p-2 whitespace-nowrap">{e.event_type}</td>
                  <td className="p-2"><pre className="text-xs overflow-auto max-h-24">{JSON.stringify(e.payload, null, 2)}</pre></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Artifacts */}
      <div className="bg-white rounded-lg shadow p-4">
        <div className="flex items-center justify-between mb-2">
          <h2 className="font-semibold">Project Artifacts</h2>
          {selectedRunId && (<a href={zipUrl(projectId, selectedRunId)} className="text-sm px-3 py-1 border rounded hover:bg-slate-100">Download ZIP</a>)}
          {deliveryStatus?.is_deliverable && (
            <a href="#" className="text-sm px-3 py-1 bg-green-600 text-white rounded hover:bg-green-700">Download Final Project</a>
          )}
        </div>
        {manifest.length === 0 ? (
          <div className="text-sm text-slate-500">No artifacts generated yet.</div>
        ) : (
          <div className="max-h-64 overflow-auto border rounded text-sm">
            <table className="w-full">
              <thead className="bg-slate-100"><tr><th className="text-left p-2">Path</th><th className="text-left p-2">Lang</th><th className="text-left p-2">Bytes</th></tr></thead>
              <tbody>
                {manifest.map((m, idx) => (<tr key={`${m.path}-${idx}`} className="border-t"><td className="p-2">{m.path}</td><td className="p-2">{m.language}</td><td className="p-2">{m.bytes}</td></tr>))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Legacy Runs + Events (keeping for compatibility) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-lg shadow p-4">
          <div className="flex items-center justify-between mb-2">
            <h2 className="font-semibold">Runs</h2>
            <button onClick={loadRuns} className="text-sm px-3 py-1 border rounded hover:bg-slate-100">Refresh</button>
          </div>
          {runs.length === 0 ? (
            <div className="text-sm text-slate-500">No runs yet.</div>
          ) : (
            <div className="max-h-64 overflow-auto border rounded text-sm">
              <table className="w-full">
                <thead className="bg-slate-100"><tr><th className="text-left p-2">Run ID</th><th className="text-left p-2">Status</th><th className="text-left p-2">Started</th></tr></thead>
                <tbody>
                  {runs.map((r) => (
                    <tr key={r.run_id} className="border-t hover:bg-slate-50">
                      <td className="p-2"><button onClick={() => selectRun(r.run_id)} className={`underline ${selectedRunId === r.run_id ? "text-blue-600" : ""}`}>{r.run_id.slice(0,8)}...</button></td>
                      <td className="p-2">{r.status}</td>
                      <td className="p-2">{r.started_at || ""}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <h2 className="font-semibold mb-2">Event Timeline</h2>
          <div className="max-h-64 overflow-auto border rounded text-sm">
            <table className="w-full">
              <thead className="bg-slate-100"><tr><th className="text-left p-2">Time</th><th className="text-left p-2">Agent</th><th className="text-left p-2">Type</th><th className="text-left p-2">Payload</th></tr></thead>
              <tbody>
                {(runDetail?.events || []).concat(liveEvents || []).map((e: any) => (
                  <tr key={`${e.id}-${e.timestamp}`} className="border-t align-top">
                    <td className="p-2 whitespace-nowrap">{e.timestamp || ""}</td>
                    <td className="p-2 whitespace-nowrap">{e.agent}</td>
                    <td className="p-2 whitespace-nowrap">{e.event_type}</td>
                    <td className="p-2"><pre className="text-xs overflow-auto max-h-24">{JSON.stringify(e.payload, null, 2)}</pre></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Artifacts */}
      <div className="bg-white rounded-lg shadow p-4">
        <div className="flex items-center justify-between mb-2">
          <h2 className="font-semibold">Artifacts</h2>
          {selectedRunId && (<a href={zipUrl(projectId, selectedRunId)} className="text-sm px-3 py-1 border rounded hover:bg-slate-100">Download ZIP</a>)}
        </div>
        {manifest.length === 0 ? (
          <div className="text-sm text-slate-500">No manifest or artifacts not yet generated.</div>
        ) : (
          <div className="max-h-64 overflow-auto border rounded text-sm">
            <table className="w-full">
              <thead className="bg-slate-100"><tr><th className="text-left p-2">Path</th><th className="text-left p-2">Lang</th><th className="text-left p-2">Bytes</th></tr></thead>
              <tbody>
                {manifest.map((m, idx) => (<tr key={`${m.path}-${idx}`} className="border-t"><td className="p-2">{m.path}</td><td className="p-2">{m.language}</td><td className="p-2">{m.bytes}</td></tr>))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

function safeJson(s: string): any | undefined { try { return s ? JSON.parse(s) : undefined; } catch { return undefined; } }
function inferCurrentStep(runDetail: any, events: any[]): "pm" | "arch" | "dev" | "qa" | "done" { const all = (runDetail?.events || []).concat(events || []); const last = [...all].reverse().find((e) => e.agent === "ORCH" && e.event_type === "STEP_CHANGED"); if (last?.payload?.to) return last.payload.to; const qa = [...all].reverse().find((e) => e.agent === "QA" && (e.event_type === "QA_PASSED" || e.event_type === "QA_FAILED")); return qa ? (qa.event_type === "QA_PASSED" ? "done" : "dev") : "pm"; }

function TaskEditor({ task, onChange, onSave, onCancel }: { task: Task; onChange: (t: Task) => void; onSave: (t: Task) => void; onCancel: () => void }) {
  return (
    <div className="bg-white rounded-lg shadow p-4 space-y-2">
      <h2 className="font-semibold">Edit Task</h2>
      <label className="text-sm">Title</label>
      <input className="border rounded px-3 py-2 w-full" value={task.title} onChange={(e) => onChange({ ...task, title: e.target.value })} />
      <label className="text-sm">Description</label>
      <textarea className="border rounded px-3 py-2 w-full h-24" value={task.description} onChange={(e) => onChange({ ...task, description: e.target.value })} />
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div>
          <label className="text-sm">Priority</label>
          <select className="border rounded px-3 py-2 w-full" value={task.priority} onChange={(e) => onChange({ ...task, priority: e.target.value as Task["priority"] })}>
            <option>Low</option>
            <option>Medium</option>
            <option>High</option>
          </select>
        </div>
        <div>
          <label className="text-sm">Assignee</label>
          <select className="border rounded px-3 py-2 w-full" value={task.assignee} onChange={(e) => onChange({ ...task, assignee: e.target.value as Task["assignee"] })}>
            <option value="pm">PM</option>
            <option value="architect">Architect</option>
            <option value="designer">Designer</option>
            <option value="developer">Developer</option>
            <option value="qa">QA</option>
          </select>
        </div>
        <div>
          <label className="text-sm">Status</label>
          <select className="border rounded px-3 py-2 w-full" value={task.status} onChange={(e) => onChange({ ...task, status: e.target.value as Task["status"] })}>
            {STATUSES.map((s) => (<option key={s} value={s}>{STATUS_LABEL[s]}</option>))}
          </select>
        </div>
      </div>
      <div className="space-x-2">
        <button onClick={() => onSave(task)} className="bg-blue-600 hover:bg-blue-700 text-white rounded px-4 py-2">Save</button>
        <button onClick={onCancel} className="px-3 py-2 border rounded hover:bg-slate-100">Cancel</button>
      </div>
    </div>
  );
}
