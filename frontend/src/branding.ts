import logo from './assets/Logo.webp';
export const platform = 'Space-Based Infrastructure Intelligence Platform';
export function pageTitle(path: string) {
  const titles: Record<string, string> = {
    '/': 'Overview',
    '/cases': 'Case queue',
    '/history': 'History and reports',
    '/imagery': 'Satellite imagery',
    '/map': 'GIS map',
    '/profile': 'My profile',
    '/access': 'Administration',
  };
  return (path.startsWith('/cases/') ? 'Case details' : (titles[path] ?? 'Page not found')) + ' · ' + platform;
}
// Display only the orbital mark from the original logo inside the square tab icon.
export function installIcon() {
  const image = new Image();
  image.onload = () => {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 64;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.drawImage(image, 120, 460, 610, 610, 0, 0, 64, 64);
    const icon = document.createElement('link');
    icon.rel = 'icon';
    icon.type = 'image/png';
    icon.href = canvas.toDataURL();
    document.head.appendChild(icon);
  };
  image.src = logo;
}
