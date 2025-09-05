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
} from "@/lib/api";
import { useParams } from "next/navigation";

const ReactFlowCanvas = dynamic(() => import("@/components/ReactFlowCanvas"), { ssr: false });

const STATUSES: Task["status"][] = ["Backlog", "InProgress", "InQA", "Done"];
const STATUS_LABEL: Record<Task["status"], string> = { Backlog: "Backlog", InProgress: "In Progress", InQA: "In QA", Done: "Done" };

export default function ProjectDetailPage() {
  const params = useParams<{ id: string }>();
  const projectId = Number(params?.id);

  const [tasks, setTasks] = useState<Task[]>([]);
  const [editingTask, setEditingTask] = useState<Task | null>(null);
  const [requirements, setRequirements] = useState("");
  const [constraintsText, setConstraintsText] = useState("");

  const [runs, setRuns] = useState<any[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [runDetail, setRunDetail] = useState<any | null>(null);
  const [manifest, setManifest] = useState<any[]>([]);

  const wsRef = useRef<WebSocket | null>(null);
  const [liveEvents, setLiveEvents] = useState<any[]>([]);
  const dragTaskRef = useRef<Task | null>(null);

  const loadTasks = useCallback(async () => { setTasks(await listTasks(projectId)); }, [projectId]);
  const loadRuns = useCallback(async () => { setRuns(await listRunsHistory(projectId)); }, [projectId]);
  const loadRunDetailAndManifest = useCallback(async (run_id: string) => {
    const d = await getRunDetail(projectId, run_id); setRunDetail(d);
    try { setManifest(await getManifest(projectId, run_id)); } catch { setManifest([]); }
  }, [projectId]);

  useEffect(() => { loadTasks(); loadRuns(); const t = setInterval(loadTasks, 5000); return () => clearInterval(t); }, [loadTasks, loadRuns]);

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
        if (data.event_type === "RUN_COMPLETED" || data.event_type === "DEV_COMPLETED" || data.event_type.startsWith("QA_")) {
          loadRuns();
          const rid = data?.payload?.run_id; if (rid) loadRunDetailAndManifest(rid);
        }
      } catch {}
    };
  }, [projectId, loadRuns, loadRunDetailAndManifest]);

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
    const step = inferCurrentStep(runDetail, liveEvents);
    const mk = (id: string, label: string, x: number, active: boolean): Node => ({ id, position: { x, y: 0 }, data: { label: `${label}${active ? " (current)" : ""}` }, style: { padding: 12, borderRadius: 8, border: `2px solid ${active ? "#22c55e" : "#64748b"}`, background: active ? "#dcfce7" : "#f8fafc" } });
    return [mk("pm","PM",0,step==="pm"), mk("arch","Architect",250,step==="arch"), mk("dev","Developer",500,step==="dev"), mk("qa","QA",750,step==="qa"||step==="done")];
  }, [runDetail, liveEvents]);

  const edges: Edge[] = useMemo(() => [{ id: "e1", source: "pm", target: "arch", animated: true },{ id: "e2", source: "arch", target: "dev", animated: true },{ id: "e3", source: "dev", target: "qa", animated: true }], []);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold">Project #{projectId}</h1>
        <a href="/projects" className="text-sm underline">← Projects</a>
      </div>

      {/* Kanban */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        {STATUSES.map((status) => (
          <div key={status} onDragOver={allowDrop} onDrop={onDropTo(status)} className="bg-white rounded-lg shadow p-3">
            <div className="font-semibold mb-2">{STATUS_LABEL[status]}</div>
            <div className="space-y-2">
              {tasksByStatus[status].map((t) => (
                <div key={t.id} draggable onDragStart={onDragStart(t)} onClick={() => setEditingTask(t)} className="border rounded p-2 cursor-move bg-slate-50 hover:bg-slate-100">
                  <div className="font-medium text-sm">{t.title}</div>
                  <div className="text-xs text-slate-500">{t.assignee} • {t.priority}</div>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
      <div><button onClick={onCreateTask} className="text-sm px-3 py-1 border rounded hover:bg-slate-100">+ New Task</button></div>

      {editingTask && (<TaskEditor task={editingTask} onChange={setEditingTask} onSave={onSaveTask} onCancel={() => setEditingTask(null)} />)}

      {/* Run Starter + Agent Graph */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-lg shadow p-4 space-y-3">
          <h2 className="font-semibold">Start Run</h2>
          <label className="text-sm">Requirements</label>
          <textarea value={requirements} onChange={(e) => setRequirements(e.target.value)} className="border rounded px-3 py-2 w-full h-24" />
          <label className="text-sm">Constraints (JSON)</label>
          <textarea value={constraintsText} onChange={(e) => setConstraintsText(e.target.value)} className="border rounded px-3 py-2 w-full h-24" />
          <div className="space-x-2">
            <button onClick={startPipeline} disabled={!requirements.trim()} className="bg-blue-600 hover:bg-blue-700 text-white rounded px-4 py-2 disabled:opacity-50">Start</button>
            <button onClick={connectWS} className="px-3 py-2 border rounded hover:bg-slate-100">Connect Live</button>
          </div>
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <h2 className="font-semibold mb-2">Agent Graph</h2>
          <ReactFlowCanvas nodes={nodes} edges={edges} />
        </div>
      </div>

      {/* Runs + Events */}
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
