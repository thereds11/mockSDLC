"use client";

import React from "react";
import ReactFlow, { Background, Controls, MiniMap, Edge, Node } from "reactflow";
import "reactflow/dist/style.css";

export default function ReactFlowCanvas({ nodes, edges }: { nodes: Node[]; edges: Edge[] }) {
  return (
    <div className="h-56 border rounded">
      <ReactFlow nodes={nodes} edges={edges} fitView>
        <Background />
        <MiniMap />
        <Controls />
      </ReactFlow>
    </div>
  );
}
