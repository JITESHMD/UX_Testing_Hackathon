/** The sign-in loader: three rings turning on different 3D axes. Used only on the login card. */
export default function SignInLoader() {
  return (
    <div role="status" className="flex flex-col items-center gap-3 py-2">
      <span className="gyro" aria-hidden="true">
        <span className="gyro-ring gyro-ring-a" />
        <span className="gyro-ring gyro-ring-b" />
        <span className="gyro-ring gyro-ring-c" />
        <span className="gyro-core" />
      </span>
      <span className="font-display text-sm font-medium text-hx-dark">Signing you in…</span>
    </div>
  );
}
