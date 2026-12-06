import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import { Layout } from "./components/Layout";
import { AlertCenterPage } from "./pages/AlertCenterPage";
import { DatasetManagementPage } from "./pages/DatasetManagementPage";
import { DisasterMonitoringPage } from "./pages/DisasterMonitoringPage";
import { EnvironmentalAnalyticsPage } from "./pages/EnvironmentalAnalyticsPage";
import { ExecutiveOverviewPage } from "./pages/ExecutiveOverviewPage";
import { ExplainableAIPage } from "./pages/ExplainableAIPage";
import { GeospatialExplorerPage } from "./pages/GeospatialExplorerPage";
import { HazardIntelligencePage } from "./pages/HazardIntelligencePage";
import { LandingPage } from "./pages/LandingPage";
import { ModelEvaluationPage } from "./pages/ModelEvaluationPage";
import { ModelRegistryPage } from "./pages/ModelRegistryPage";
import { ModelTrainingPage } from "./pages/ModelTrainingPage";
import { PredictionHistoryPage } from "./pages/PredictionHistoryPage";
import { SatelliteAnalysisPage } from "./pages/SatelliteAnalysisPage";
import { SystemSettingsPage } from "./pages/SystemSettingsPage";

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route path="/" element={<ExecutiveOverviewPage />} />
            <Route path="/landing" element={<LandingPage />} />
            <Route path="/monitoring" element={<DisasterMonitoringPage />} />
            <Route path="/geospatial" element={<GeospatialExplorerPage />} />
            <Route path="/hazards/flood" element={<HazardIntelligencePage initialHazard="flood" />} />
            <Route path="/hazards/landslide" element={<HazardIntelligencePage initialHazard="landslide" />} />
            <Route path="/hazards/wildfire" element={<HazardIntelligencePage initialHazard="wildfire" />} />
            <Route path="/hazards/drought" element={<HazardIntelligencePage initialHazard="drought" />} />
            <Route path="/satellite" element={<SatelliteAnalysisPage />} />
            <Route path="/environment" element={<EnvironmentalAnalyticsPage />} />
            <Route path="/predictions" element={<PredictionHistoryPage />} />
            <Route path="/explainability" element={<ExplainableAIPage />} />
            <Route path="/alerts" element={<AlertCenterPage />} />
            <Route path="/datasets" element={<DatasetManagementPage />} />
            <Route path="/training" element={<ModelTrainingPage />} />
            <Route path="/models" element={<ModelRegistryPage />} />
            <Route path="/evaluation" element={<ModelEvaluationPage />} />
            <Route path="/settings" element={<SystemSettingsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
