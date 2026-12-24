import { LoginForm } from "@/components/login-form";

export default function LoginPage() {
  return (
    <div className="mx-auto mt-16 max-w-sm">
      <div className="notched border border-edge bg-crypt/90 p-8 shadow-glow">
        <p className="text-engraved text-xs text-ash">Only one may enter</p>
        <h1 className="text-engraved mt-2 text-2xl text-silver">Job Quest</h1>
        <div className="rune-rule my-5" />
        <LoginForm />
      </div>
    </div>
  );
}
