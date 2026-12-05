interface HeaderProps {
  isOnline: boolean
}

export function Header({ isOnline }: HeaderProps) {
  return (
    <header className="site-header">
      <div className="container header-inner">
        <a href="#top" className="brand" aria-label="SIGNAL home">
          <span className="brand-mark" aria-hidden="true">
            S
          </span>
          <span className="brand-text">
            <span className="brand-name">SIGNAL</span>
            <span className="brand-tagline">Community Reports</span>
          </span>
        </a>

        <nav className="header-nav" aria-label="Main navigation">
          <a href="#create-post" className="nav-link">
            Report Issue
          </a>
          <a href="#ai-overview" className="nav-link">
            AI Overview
          </a>
          <a href="#community-feed" className="nav-link">
            Community Feed
          </a>
        </nav>

        <div
          className={`network-badge ${isOnline ? 'network-badge--online' : 'network-badge--offline'}`}
          role="status"
          aria-live="polite"
        >
          <span className="network-dot" aria-hidden="true" />
          <span>{isOnline ? 'Online' : 'Offline'}</span>
        </div>
      </div>
    </header>
  )
}
