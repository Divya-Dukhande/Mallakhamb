import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Dashboard from "./pages/Dashboard";
import VideoAnalysis from "./pages/VideoAnalysis";
import AnalysisReport from "./pages/AnalysisReport";
import ReviewsAndHistory from "./pages/ReviewsAndHistory";
import PoseVisualization from "./pages/PoseVisualization";
import DataAnalytics from "./pages/DataAnalytics";
import ResearchInsights from "./pages/ResearchInsights";

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/upload" element={<VideoAnalysis />} />
        <Route path="/analysis/:id" element={<AnalysisReport />} />
        <Route path="/pose-visualization" element={<PoseVisualization />} />
        <Route path="/analytics" element={<DataAnalytics />} />
        <Route path="/reviews" element={<ReviewsAndHistory key="reviews" mode="reviews" />} />
        <Route path="/history" element={<ReviewsAndHistory key="history" mode="history" />} />
        <Route path="/research" element={<ResearchInsights />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
