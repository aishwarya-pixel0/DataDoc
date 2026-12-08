import React from "react";
import { cn } from "@/utils/cn";

interface DataTableProps {
  columns: string[];
  records: Record<string, any>[];
  dtypes?: Record<string, string>;
  maxHeight?: string;
  highlightNulls?: boolean;
  emptyText?: string;
  className?: string;
}

export function DataTable({
  columns,
  records,
  dtypes,
  maxHeight = "440px",
  highlightNulls = true,
  emptyText = "No records to display.",
  className,
}: DataTableProps) {
  if (!columns.length || !records.length) {
    return (
      <div className="rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">
        {emptyText}
      </div>
    );
  }

  return (
    <div
      className={cn("overflow-auto rounded-lg border border-border bg-card", className)}
      style={{ maxHeight }}
    >
      <table className="w-full border-collapse text-left text-xs">
        <thead className="sticky top-0 z-10 bg-muted/95 backdrop-blur">
          <tr className="border-b border-border">
            <th className="px-3 py-2.5 font-semibold text-muted-foreground">#</th>
            {columns.map((col) => (
              <th key={col} className="whitespace-nowrap px-3 py-2.5 font-semibold text-foreground">
                <div>{col}</div>
                {dtypes?.[col] && (
                  <div className="text-[10px] font-normal text-muted-foreground">{dtypes[col]}</div>
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {records.map((row, idx) => (
            <tr key={idx} className="hover:bg-muted/40 transition-colors">
              <td className="px-3 py-2 text-muted-foreground font-mono">
                {row.__row_index__ !== undefined ? row.__row_index__ : idx}
              </td>
              {columns.map((col) => {
                const val = row[col];
                const isNull = val === null || val === undefined || val === "";
                return (
                  <td
                    key={col}
                    className={cn(
                      "max-w-[220px] truncate px-3 py-2 font-mono text-[11px]",
                      isNull && highlightNulls
                        ? "bg-amber-500/10 text-amber-700 dark:text-amber-300 italic"
                        : "text-foreground"
                    )}
                    title={isNull ? "NULL / Missing" : String(val)}
                  >
                    {isNull ? "NULL" : String(val)}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
