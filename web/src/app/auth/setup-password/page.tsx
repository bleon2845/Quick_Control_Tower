import type { Metadata } from "next";
import SetupPasswordPage from "@/components/auth/SetupPasswordPage";

export const metadata: Metadata = {
  title: "Crear contraseña | Quick Control Tower",
  description: "Active su cuenta de Quick Control Tower con el código de acceso e ingrese su contraseña.",
};

export default function Page() {
  return <SetupPasswordPage />;
}
