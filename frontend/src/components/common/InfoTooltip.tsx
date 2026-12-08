import React, { useState } from "react";
import { Link } from "react-router-dom";
import { HelpCircle, BookOpen } from "lucide-react";

interface InfoTooltipProps {
  title: string;
  text: string;
  topicId?: string;
}

export function InfoTooltip({ title, text, topicId }: InfoTooltipProps) {
  const [open, setOpen] = useState(false);

  return (
    <span
      className="relative inline-flex items-center"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        type="button"
        aria-label={`Explain ${title}`}
        onClick={() => setOpen((v) => !v)}
        className="text-muted-foreground hover:text-primary transition-colors focus:outline-none"
      >
        <HelpCircle className="h-3.5 w-3.5" />
      </button>
      {open && (
        <div className="absolute bottom-full left-1/2 z-50 mb-2 w-64 -translate-x-1/2 rounded-lg border border-border bg-card p-3 text-left text-xs text-card-foreground shadow-lg">
          <p className="font-semibold text-foreground">{title}</p>
          <p className="mt-1 leading-relaxed text-muted-foreground">{text}</p>
          {topicId && (
            <Link
              to={`/app/learning?topic=${topicId}`}
              className="mt-2 inline-flex items-center gap-1 font-medium text-primary hover:underline"
            >
              <BookOpen className="h-3 w-3" />
              Read in Learning Hub
            </Link>
          )}
        </div>
      )}
    </span>
  );
}
