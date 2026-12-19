import { Routes, Route } from "react-router-dom";
import Layout from "@/components/Layout";
import Home from "@/pages/Home";
import Valuation from "@/pages/Valuation";
import Negotiate from "@/pages/Negotiate";
import Saved from "@/pages/Saved";
import About from "@/pages/About";
import ComingSoon from "@/pages/ComingSoon";
import Market from "@/pages/Market";
import Compare from "@/pages/Compare";
import Invest from "@/pages/Invest";
import Assistant from "@/pages/Assistant";
import MapPage from "@/pages/MapPage";
import Advanced from "@/pages/Advanced";
import Checklist from "@/pages/Checklist";

// One <Route> per page in src/pages; BrowserRouter already wraps this in main.tsx.
export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/valuation" element={<Valuation />} />
        <Route path="/negotiate" element={<Negotiate />} />
        <Route path="/saved" element={<Saved />} />
        <Route path="/about" element={<About />} />
        <Route path="/market" element={<Market />} />
        <Route path="/invest" element={<Invest />} />
        <Route path="/map" element={<MapPage />} />
        <Route path="/advanced" element={<Advanced />} />
        <Route path="/checklist" element={<Checklist />} />
        <Route path="/compare" element={<Compare />} />
        <Route path="/assistant" element={<Assistant />} />
        <Route path="*" element={<ComingSoon title="Page not found" notFound />} />
      </Routes>
    </Layout>
  );
}
