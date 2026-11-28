import "@/App.css";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Toaster } from "sonner";
import { AuthProvider, ProtectedRoute } from "@/context/AuthContext";
import { AppShell } from "@/components/AppShell";
import AuthPage from "@/pages/AuthPage";
import AuthCallback from "@/pages/AuthCallback";
import Library from "@/pages/Library";
import StartSetup from "@/pages/StartSetup";
import RiseSetup from "@/pages/RiseSetup";
import Play from "@/pages/Play";
import Chronicle from "@/pages/Chronicle";
import Campaigns from "@/pages/Campaigns";
import PaymentSuccess from "@/pages/PaymentSuccess";
import Billing from "@/pages/Billing";
import Creator from "@/pages/Creator";
import GiftClaim from "@/pages/GiftClaim";
import Store from "@/pages/Store";
import Storybook from "@/pages/Storybook";
import Marketplace from "@/pages/Marketplace";

function AppRouter() {
  const location = useLocation();
  if (location.hash?.includes("session_id=")) return <AuthCallback />;
  return (
    <Routes>
      <Route path="/login" element={<AuthPage />} />
      <Route path="/story/:shareId" element={<Storybook />} />
      <Route element={<ProtectedRoute><AppShell /></ProtectedRoute>}>
        <Route path="/library" element={<Library />} />
        <Route path="/start/:entryId" element={<StartSetup />} />
        <Route path="/rise" element={<RiseSetup />} />
        <Route path="/campaigns" element={<Campaigns />} />
        <Route path="/play/:pid" element={<Play />} />
        <Route path="/chronicle/:pid" element={<Chronicle />} />
        <Route path="/store" element={<Store />} />
        <Route path="/payment/success" element={<PaymentSuccess />} />
        <Route path="/billing" element={<Billing />} />
        <Route path="/creator" element={<Creator />} />
        <Route path="/gift/:code" element={<GiftClaim />} />
        <Route path="/marketplace" element={<Marketplace />} />
      </Route>
      <Route path="*" element={<Navigate to="/library" replace />} />
    </Routes>
  );
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRouter />
        <Toaster theme="dark" position="bottom-right" toastOptions={{ style: { background: "#12141A", border: "1px solid #2D3245", color: "#F0E6D2" } }} />
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
