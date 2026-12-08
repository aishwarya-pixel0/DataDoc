import React, { useState } from "react";
import { Check, Copy, Download } from "lucide-react";
import { Button } from "@/components/ui/primitives";

interface CodeViewerProps {
  code: string;
  filename?: string;
  title?: string;
}

const PYTHON_KEYWORDS = new Set([
  "import",
  "from",
  "as",
  "def",
  "return",
  "if",
  "else",
  "elif",
  "for",
  "in",
  "True",
  "False",
  "None",
  "and",
  "or",
  "not",
  "with",
]);

function highlightPythonLine(line: string): React.ReactNode {
  const trimmed = line.trimStart();
  if (trimmed.startsWith("#") || trimmed.startsWith('"""') || trimmed.startsWith("'''")) {
    return <span className="text-emerald-400/90 italic">{line}</span>;
  }
  const tokens = line.split(/(\s+|[()[\]{}.,=:])/);
  return tokens.map((tok, i) => {
    if (PYTHON_KEYWORDS.has(tok)) {
      return (
        <span key={i} className="text-sky-400 font-semibold">
          {tok}
        </span>
      );
    }
    if ((tok.startsWith('"') && tok.endsWith('"')) || (tok.startsWith("'") && tok.endsWith("'"))) {
      return (
        <span key={i} className="text-amber-300">
          {tok}
        </span>
      );
    }
    return <span key={i}>{tok}</span>;
  });
}

export function CodeViewer({ code, filename = "datadoctor_pipeline.py", title = "Generated Python Code" }: CodeViewerProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    await navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const handleDownload = () => {
    const blob = new Blob([code], { type: "text/x-python;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="overflow-hidden rounded-xl border border-slate-700/80 bg-slate-950 text-slate-100 shadow-sm">
      <div className="flex items-center justify-between border-b border-slate-800 bg-slate-900/90 px-4 py-2.5">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-slate-200">{title}</span>
          <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-400">
            {filename}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <Button
            size="sm"
            variant="ghost"
            className="h-7 text-xs text-slate-200 hover:bg-slate-800 hover:text-white"
            onClick={handleCopy}
          >
            {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? "Copied" : "Copy"}
          </Button>
          <Button
            size="sm"
            variant="ghost"
            className="h-7 text-xs text-slate-200 hover:bg-slate-800 hover:text-white"
            onClick={handleDownload}
          >
            <Download className="h-3.5 w-3.5" />
            Download .py
          </Button>
        </div>
      </div>
      <pre className="max-h-[420px] overflow-auto p-4 font-mono text-xs leading-6">
        {code.split("\n").map((line, idx) => (
          <div key={idx} className="flex">
            <span className="mr-4 w-7 select-none text-right text-slate-600">{idx + 1}</span>
            <code className="flex-1 whitespace-pre">{highlightPythonLine(line)}</code>
          </div>
        ))}
      </pre>
    </div>
  );
}
