export default function ErrorState({ message }) {
  const isOffline = !message || message.includes('Network') || message.includes('ERR_CONNECTION') || message.includes('503');
  return (
    <div className="flex flex-col items-center justify-center py-16 text-center">
      <div className="w-10 h-10 rounded-full bg-red-500/20 flex items-center justify-center mb-3">
        <svg className="w-5 h-5 text-red-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>
        </svg>
      </div>
      <p className="text-sm font-semibold text-white/80 mb-1">Backend offline</p>
      <p className="text-xs text-muted max-w-xs">
        {isOffline
          ? 'Cannot reach the API. Run docker compose up --build to start the backend.'
          : message}
      </p>
    </div>
  );
}
