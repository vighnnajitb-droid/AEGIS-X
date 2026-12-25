import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { CommandCentreLayout } from "./layouts/CommandCentreLayout";
import { AgentMonitorPage } from "./pages/AgentMonitorPage";
import { AuditActivityPage } from "./pages/AuditActivityPage";
import { CommandCentrePage } from "./pages/CommandCentrePage";
import { ComplaintDetailPage } from "./pages/ComplaintDetailPage";
import { CyberPatrollingPage } from "./pages/CyberPatrollingPage";
import { EvidenceVaultPage } from "./pages/EvidenceVaultPage";
import { IndicatorIntelligencePage } from "./pages/IndicatorIntelligencePage";
import { IntelligenceMemoryPage } from "./pages/IntelligenceMemoryPage";
import { InvestigationRoomPage } from "./pages/InvestigationRoomPage";
import { NcrpComplaintsPage } from "./pages/NcrpComplaintsPage";
import { NeuralThreatGraphPage } from "./pages/NeuralThreatGraphPage";
import { PaymentIntelligencePage } from "./pages/PaymentIntelligencePage";
import { PredictiveIntelligencePage } from "./pages/PredictiveIntelligencePage";
import { ReportsPage } from "./pages/ReportsPage";
import { RiskAssessmentPage } from "./pages/RiskAssessmentPage";
import { SystemSettingsPage } from "./pages/SystemSettingsPage";
import { WebsiteIntelligencePage } from "./pages/WebsiteIntelligencePage";

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<CommandCentreLayout />}>
        <Route path="/" element={<CommandCentrePage />} />
        <Route path="/ncrp-complaints" element={<NcrpComplaintsPage />} />
        <Route path="/ncrp-complaints/:complaintId" element={<ComplaintDetailPage />} />
        <Route path="/investigation-room" element={<InvestigationRoomPage />} />
        <Route path="/investigation-room/:investigationId" element={<InvestigationRoomPage />} />
        <Route path="/website-investigation" element={<WebsiteIntelligencePage />} />
        <Route path="/payment-intelligence" element={<PaymentIntelligencePage />} />
        <Route path="/neural-threat-graph" element={<NeuralThreatGraphPage />} />
        <Route path="/intelligence-memory" element={<IntelligenceMemoryPage />} />
        <Route path="/evidence-vault" element={<EvidenceVaultPage />} />
        <Route path="/risk-analytics" element={<RiskAssessmentPage />} />
        <Route path="/agent-monitor" element={<AgentMonitorPage />} />
        <Route path="/cyber-patrolling" element={<CyberPatrollingPage />} />
        <Route path="/predictive-intelligence" element={<PredictiveIntelligencePage />} />
        <Route path="/intelligence-reports" element={<ReportsPage />} />
        <Route path="/audit-activity" element={<AuditActivityPage />} />
        <Route path="/system-settings" element={<SystemSettingsPage />} />
        <Route path="/threat-intelligence" element={<IndicatorIntelligencePage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
