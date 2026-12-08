import React from "react";
import { Card, CardContent } from "@/components/ui/primitives";
import { cn } from "@/utils/cn";

interface StatCardProps {
  label: string;
  value: string | number;
  subtitle?: string;
  icon?: React.ReactNode;
  accent?: "default" | "success" | "warning" | "danger";
  tooltip?: React.ReactNode;
  className?: string;
}

export function StatCard({
  label,
  value,
  subtitle,
  icon,
  accent = "default",
  tooltip,
  className,
}: StatCardProps) {
  const accentColors = {
    default: "text-primary",
    success: "text-emerald-600 dark:text-emerald-400",
    warning: "text-amber-600 dark:text-amber-400",
    danger: "text-red-600 dark:text-red-400",
  };

  return (
    <Card className={cn("overflow-hidden", className)}>
      <CardContent className="p-4">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
              <span className="truncate">{label}</span>
              {tooltip}
            </div>
            <div className={cn("mt-1.5 text-2xl font-bold tracking-tight", accentColors[accent])}>
              {value}
            </div>
            {subtitle && (
              <p className="mt-1 text-xs text-muted-foreground line-clamp-2">{subtitle}</p>
            )}
          </div>
          {icon && (
            <div className="rounded-lg bg-muted p-2 text-muted-foreground shrink-0">
              {icon}
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
