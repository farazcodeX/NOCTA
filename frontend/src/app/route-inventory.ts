/** Approved screen inventory; these are plans, not registered empty feature pages. */
export const plannedRouteGroups = {
  public: ['home', 'search', 'playlist/:id', 'track/:id', 'artist/:username'],
  auth: ['sign-in', 'register', 'verify-email', 'password-reset'],
  authenticated: ['library', 'feed', 'notifications'],
  account: ['profile', 'settings'],
  overlays: ['now-playing', 'queue'],
} as const;
export const routes = {
  home: '/',
  designPreview: '/design-preview',
  designSystem: '/design-system',
} as const;
