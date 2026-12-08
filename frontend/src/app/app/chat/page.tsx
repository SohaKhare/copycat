import { redirect } from "next/navigation";

/** Chat moved to /app (it is the home screen). Old links keep working. */
export default function ChatRedirect() {
  redirect("/app");
}
