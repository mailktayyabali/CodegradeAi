"use client";

import React from "react";
import dynamic from "next/dynamic";

const MonacoEditor = dynamic(() => import("@monaco-editor/react"), {
  ssr: false,
  loading: () => (
    <div className="flex h-full items-center justify-center bg-slate-950 font-mono text-xs text-slate-400">
      Loading code editor...
    </div>
  ),
});

const LANG_TO_MONACO: Record<string, string> = {
  python: "python",
  c: "c",
  cpp: "cpp",
  java: "java",
  javascript: "javascript",
};

interface CodeEditorProps {
  language: string;
  value: string;
  onChange: (value: string) => void;
  readOnly?: boolean;
  onPasteLength?: (length: number) => void;
}

export function CodeEditor({
  language,
  value,
  onChange,
  readOnly = false,
  onPasteLength,
}: CodeEditorProps) {
  return (
    <div
      className="h-full w-full overflow-hidden rounded-lg border border-slate-800 bg-slate-950"
      onPasteCapture={(e) => {
        if (!onPasteLength) return;
        const pasted = e.clipboardData?.getData("text") || "";
        if (pasted.length > 0) {
          onPasteLength(pasted.length);
        }
      }}
    >
      <MonacoEditor
        height="100%"
        theme="vs-dark"
        language={LANG_TO_MONACO[language] || "plaintext"}
        value={value}
        onChange={(next) => onChange(next ?? "")}
        options={{
          readOnly,
          minimap: { enabled: false },
          fontSize: 13,
          scrollBeyondLastLine: false,
          automaticLayout: true,
          tabSize: 4,
          wordWrap: "off",
        }}
      />
    </div>
  );
}
