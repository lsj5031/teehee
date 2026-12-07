export interface ReceiverAddress {
  host: string;
  port: number;
}

export function formatReceiverAddress({ host, port }: ReceiverAddress): string {
  return host.includes(":") ? `[${host}]:${port}` : `${host}:${port}`;
}

/** Bare IPv6 uses the default port. An explicit IPv6 port follows `]`. */
export function parseReceiverAddress(input: string): ReceiverAddress | string {
  const text = input.trim();
  if (/\s/.test(text)) return "An address can't contain spaces.";
  let host = text;
  let portText: string | undefined;
  if (text.startsWith("[")) {
    const match = /^\[([^\[\]]+)\](?::(.*))?$/.exec(text);
    if (!match || !match[1].includes(":")) return "Enter an IPv6 address in brackets.";
    [, host, portText] = match;
  } else if (text.split(":").length <= 2) {
    [host, portText] = text.split(":");
  }

  if (host.includes(":")) {
    // Validate the literal separately from an optional interface scope.
    const literal = /^([0-9a-f:.]+)(?:%[\w.-]+)?$/i.exec(host);
    if (!literal || !URL.canParse(`http://[${literal[1]}]/`)) {
      return "Enter a valid IPv6 address.";
    }
  } else if (!host || /[\[\]\/\\?#@]/.test(host)) {
    return "Enter a host or IP address.";
  }

  const port = Number(portText ?? 5000);
  if (
    (portText !== undefined && !/^\d+$/.test(portText)) ||
    port < 1 || port > 65535
  ) {
    return "The port must be a number between 1 and 65535.";
  }
  return { host, port };
}
