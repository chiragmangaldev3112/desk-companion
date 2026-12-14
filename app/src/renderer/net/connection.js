import { ClientMsg } from '../../shared/constants.js';

/** The WebSocket to the backend: reconnects by itself and routes each message to its handler. */
export class Connection {
  /** @param {{ port: string }} config  @param {() => Promise<{token: string}>} readConfig */
  constructor(config, readConfig, handlers) {
    this.config = config;
    this.readConfig = readConfig;
    this.handlers = handlers;
    this.socket = null;
    this.onOpen = () => {};
  }

  async connect() {
    const { token } = await this.readConfig(); // re-read each time: the backend may have only just created it
    this.socket = new WebSocket(`ws://127.0.0.1:${this.config.port}/ws?token=${encodeURIComponent(token)}`);
    this.socket.onopen = () => this.onOpen();
    this.socket.onmessage = (event) => {
      const message = JSON.parse(event.data);
      this.handlers[message.type]?.(message);
    };
    this.socket.onclose = () => setTimeout(() => this.connect(), 1500);
  }

  get isOpen() {
    return this.socket?.readyState === 1;
  }

  send(type, fields = {}) {
    if (this.isOpen) this.socket.send(JSON.stringify({ type, ...fields }));
  }

  interrupt() {
    this.send(ClientMsg.INTERRUPT);
  }

  drop() {
    this.socket?.close();
  }
}
