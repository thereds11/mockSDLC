"use client";

import { useEffect, useState } from "react";
import { listProjects, createProject, deleteProject, type Project } from "@/lib/api";
import { Modal } from "@/components/Modal";

export default function ProjectsPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(false);
  const [openCreate, setOpenCreate] = useState(false);
  const [openDeleteId, setOpenDeleteId] = useState<number | null>(null);

  const [title, setTitle] = useState("");
  const [requirements, setRequirements] = useState("");

  const load = async () => {
    setLoading(true);
    try { setProjects(await listProjects()); } finally { setLoading(false); }
  };

  useEffect(() => { load(); }, []);

  const onCreate = async () => {
    await createProject(title.trim(), requirements.trim());
    setOpenCreate(false); setTitle(""); setRequirements("");
    await load();
  };

  const onConfirmDelete = async () => {
    if (openDeleteId == null) return;
    await deleteProject(openDeleteId);
    setOpenDeleteId(null);
    await load();
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold">Projects</h1>
        <button onClick={() => setOpenCreate(true)} className="bg-blue-600 hover:bg-blue-700 text-white rounded px-4 py-2">New Project</button>
      </div>

      <div className="bg-white rounded-lg shadow p-4">
        {loading ? (
          <div className="text-sm text-slate-500">Loading...</div>
        ) : projects.length === 0 ? (
          <div className="text-sm text-slate-500">No projects found.</div>
        ) : (
          <ul className="divide-y">
            {projects.map((p) => (
              <li key={p.id} className="py-3 flex items-center justify-between">
                <div>
                  <div className="font-medium">{p.title}</div>
                  <div className="text-xs text-slate-500">{p.status}</div>
                </div>
                <div className="space-x-2">
                  <a href={`/projects/${p.id}`} className="text-blue-600 hover:underline text-sm">Open</a>
                  <button onClick={() => setOpenDeleteId(p.id)} className="text-red-600 hover:underline text-sm">Delete</button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      {/* Create Modal */}
      <Modal open={openCreate} onClose={() => setOpenCreate(false)} title="Create Project">
        <label className="block text-sm">Title</label>
        <input className="border rounded px-3 py-2 w-full" value={title} onChange={(e) => setTitle(e.target.value)} />
        <label className="block text-sm mt-2">Client Requirements</label>
        <textarea className="border rounded px-3 py-2 w-full h-24" value={requirements} onChange={(e) => setRequirements(e.target.value)} />
        <div className="mt-3 space-x-2">
          <button onClick={onCreate} disabled={!(title.trim() && requirements.trim())} className="bg-blue-600 hover:bg-blue-700 text-white rounded px-4 py-2 disabled:opacity-50">Create</button>
          <button onClick={() => setOpenCreate(false)} className="px-3 py-2 border rounded hover:bg-slate-100">Cancel</button>
        </div>
      </Modal>

      {/* Confirm Delete Modal */}
      <Modal open={openDeleteId != null} onClose={() => setOpenDeleteId(null)} title="Delete Project?">
        <p className="text-sm">This will permanently remove the project and its events. Continue?</p>
        <div className="mt-3 space-x-2">
          <button onClick={onConfirmDelete} className="bg-red-600 hover:bg-red-700 text-white rounded px-4 py-2">Delete</button>
          <button onClick={() => setOpenDeleteId(null)} className="px-3 py-2 border rounded hover:bg-slate-100">Cancel</button>
        </div>
      </Modal>
    </div>
  );
}
