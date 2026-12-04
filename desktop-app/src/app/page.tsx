import { Suspense } from "react";
import Chat from "@/components/Chat";

export default function Home() {
  // Chat reads ?ask=... (set by the Data page), which needs a Suspense boundary.
  return (
    <Suspense>
      <Chat />
    </Suspense>
  );
}
