import { Link } from "react-router-dom";
import { Card } from "@/components/Layout";
import { StateIllustration } from "@/components/MotionPrimitives";

export default function ComingSoon({ title, notFound = false }: { title: string; notFound?: boolean }) {
  return (
    <div className="bz-wrap">
      <Card testid="coming-soon-card" className="max-w-xl">
        <StateIllustration kind={notFound ? "error" : "empty"} alt={notFound ? "Page not found illustration" : "Coming soon illustration"} className="mb-3 h-24 w-36" />
        <p className="bz-eyebrow">{notFound ? "404" : "Coming soon"}</p>
        <h1 className="bz-h2 mt-1 text-2xl">{title}</h1>
        <p className="bz-muted mt-2">{notFound ? "This page does not exist." : "This screen is part of the next build step."}</p>
        <Link to="/valuation" className="bz-btn bz-btn-primary mt-4" data-testid="coming-soon-valuation-link">Check a property</Link>
      </Card>
    </div>
  );
}
