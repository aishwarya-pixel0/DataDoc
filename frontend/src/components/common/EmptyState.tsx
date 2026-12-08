import React from "react";
import { useNavigate } from "react-router-dom";
import { Database, Upload } from "lucide-react";
import { Button, Card, CardContent } from "@/components/ui/primitives";

interface EmptyStateProps {
  title?: string;
  description?: string;
  actionLabel?: string;
  actionPath?: string;
  icon?: React.ReactNode;
}

export function EmptyState({
  title = "No Active Dataset Session",
  description = "Upload a CSV or Excel dataset, or load one of the bundled demonstration datasets to begin analysis.",
  actionLabel = "Go to Upload Dataset",
  actionPath = "/app/upload",
  icon,
}: EmptyStateProps) {
  const navigate = useNavigate();

  return (
    <Card className="border-dashed">
      <CardContent className="flex flex-col items-center justify-center py-14 text-center">
        <div className="mb-4 rounded-full bg-primary/10 p-4 text-primary">
          {icon || <Database className="h-8 w-8" />}
        </div>
        <h3 className="text-lg font-semibold">{title}</h3>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">{description}</p>
        {actionLabel && (
          <Button className="mt-5" onClick={() => navigate(actionPath)}>
            <Upload className="h-4 w-4" />
            {actionLabel}
          </Button>
        )}
      </CardContent>
    </Card>
  );
}
