import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ToastContainer } from "@/components/common/ToastContainer";
import { AppProvider } from "@/context/AppContext";
import { DashboardLayout } from "@/layouts/DashboardLayout";
import { ClassImbalancePage } from "@/pages/ClassImbalancePage";
import { DuplicatesPage } from "@/pages/DuplicatesPage";
import { FeatureAnalysisPage } from "@/pages/FeatureAnalysisPage";
import { HistoryPage } from "@/pages/HistoryPage";
import { LandingPage } from "@/pages/LandingPage";
import { LearningHubPage } from "@/pages/LearningHubPage";
import { MissingValuesPage } from "@/pages/MissingValuesPage";
import { MLPlaygroundPage } from "@/pages/MLPlaygroundPage";
import { OutliersPage } from "@/pages/OutliersPage";
import { OverviewPage } from "@/pages/OverviewPage";
import { PreprocessingPage } from "@/pages/PreprocessingPage";
import { ProfilingPage } from "@/pages/ProfilingPage";
import { QualityPage } from "@/pages/QualityPage";
import { ReportsPage } from "@/pages/ReportsPage";
import { UploadPage } from "@/pages/UploadPage";

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/app" element={<DashboardLayout />}>
        <Route index element={<Navigate to="/app/overview" replace />} />
        <Route path="overview" element={<OverviewPage />} />
        <Route path="upload" element={<UploadPage />} />
        <Route path="profiling" element={<ProfilingPage />} />
        <Route path="quality" element={<QualityPage />} />
        <Route path="missing" element={<MissingValuesPage />} />
        <Route path="duplicates" element={<DuplicatesPage />} />
        <Route path="outliers" element={<OutliersPage />} />
        <Route path="features" element={<FeatureAnalysisPage />} />
        <Route path="preprocessing" element={<PreprocessingPage />} />
        <Route path="imbalance" element={<ClassImbalancePage />} />
        <Route path="ml" element={<MLPlaygroundPage />} />
        <Route path="history" element={<HistoryPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="learning" element={<LearningHubPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <AppRoutes />
        <ToastContainer />
      </BrowserRouter>
    </AppProvider>
  );
}
