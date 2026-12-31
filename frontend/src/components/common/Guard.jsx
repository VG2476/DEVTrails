import { Component, useEffect, useState } from 'react';
import { Button, Loaded } from './ui';

const Again = () => <Button onClick={() => window.location.reload()}>Load it again</Button>;

/** Shown while a page's file is on its way. After 8 seconds it stops pretending all is well. */
export function Opening() {
  const [late, setLate] = useState(false);
  useEffect(() => { const t = setTimeout(() => setLate(true), 8000); return () => clearTimeout(t); }, []);
  return <><Loaded from={{ loading: true }} />{late && <div role="status" className="py-6 text-center space-y-4"><p>This is taking longer than usual. Your connection may be slow.</p><Again /></div>}</>;
}

/** Keeps the rest of the site working when one part can't be loaded or breaks. Decoration passes `instead`, and is simply left out. */
export class Guard extends Component {
  state = { broken: false };

  static getDerivedStateFromError() { return { broken: true }; }

  render() {
    if (!this.state.broken) return this.props.children;
    if (this.props.instead !== undefined) return this.props.instead;
    return (
      <div role="alert" className="p-6 pt-52 text-center space-y-4">
        <p>This page couldn&apos;t be loaded. Your connection may have dropped, or the site was just updated.</p>
        <Again />
      </div>
    );
  }
}
