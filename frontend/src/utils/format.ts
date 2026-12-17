export function formatINR(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return 'Data unavailable';
  return '₹' + Number(val).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function formatCr(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return 'Data unavailable';
  return '₹' + Number(val).toLocaleString('en-IN', { maximumFractionDigits: 2 }) + ' Cr';
}

export function formatNum(val: number | null | undefined, suffix = ''): string {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return 'Data unavailable';
  return Number(val).toLocaleString('en-IN', { maximumFractionDigits: 2 }) + suffix;
}

export function formatShortTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString('en-IN', {
      day: '2-digit',
      month: 'short',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return iso;
  }
}
