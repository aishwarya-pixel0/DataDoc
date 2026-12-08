import React from "react";
import { CheckCircle2, AlertTriangle, Info, XCircle, X } from "lucide-react";
import { useApp } from "@/context/AppContext";
import { cn } from "@/utils/cn";

export function ToastContainer() {
  const { toasts, removeToast } = useApp();
  if (!toasts.length) return null;

  const styles = {
    info: "border-primary/40 bg-card text-foreground",
    success: "border-emerald-500/40 bg-card text-emerald-700 dark:text-emerald-300",
    warning: "border-amber-500/40 bg-card text-amber-700 dark:text-amber-300",
    error: "border-red-500/40 bg-card text-red-700 dark:text-red-300",
  };

  const icons = {
    info: <Info className="h-4 w-4 text-primary shrink-0" />,
    success: <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />,
    warning: <AlertTriangle className="h-4 w-4 text-amber-500 shrink-0" />,
    error: <XCircle className="h-4 w-4 text-red-500 shrink-0" />,
  };

  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none">
      {toasts.map((t) => (
        <div
          key={t.id}
          className={cn(
            "pointer-events-auto flex items-start gap-2.5 rounded-lg border p-3.5 shadow-lg transition-all",
            styles[t.variant]
          )}
        >
          {icons[t.variant]}
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium">{t.title}</p>
            {t.description && (
              <p className="mt-0.5 text-xs text-muted-foreground break-words">{t.description}</p>
            )}
          </div>
          <button
            onClick={() => removeToast(t.id)}
            className="text-muted-foreground hover:text-foreground"
            aria-label="Close notification"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      ))}
    </div>
  );
}
