// Live camera for the voice assistant: webcam on a computer, back camera on a phone.
// Sends one JPEG per second, the Live API's maximum, while the camera is on.
export class LiveCamera {
  constructor({ video, send, onState = () => {}, fps = 1, maxSide = 768, quality = 0.7 }) {
    Object.assign(this, { video, send, onState, fps, maxSide, quality });
    this.facing = "environment"; // back camera; computers fall back to the webcam
    this.canvas = document.createElement("canvas");
    this.stream = null;
    this.timer = null;
    this.run = 0; // goes up on every start/stop, so a late permission answer is ignored
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) this.stop();
    });
  }

  get on() { return this.stream !== null; }

  // Call from a tap or click. Throws NotAllowedError if the user says no.
  async start() {
    this.stop();
    const run = this.run;
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: false, // the mic already has its own stream
      video: { facingMode: { ideal: this.facing }, width: { ideal: 1280 }, height: { ideal: 720 } },
    });
    if (run !== this.run) { stream.getTracks().forEach((t) => t.stop()); return; }
    this.stream = stream;
    const track = stream.getVideoTracks()[0];
    track.addEventListener("ended", () => { if (this.stream === stream) this.stop(); });
    this.video.muted = true;
    this.video.playsInline = true; // without this, iPhone opens the video full screen
    this.video.srcObject = stream;
    // Mirror the preview for front cameras and webcams. The sent frame is never mirrored.
    const back = track.getSettings().facingMode === "environment";
    this.video.style.transform = back ? "" : "scaleX(-1)";
    await this.video.play();
    if (run !== this.run) return;
    const cams = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === "videoinput");
    if (run !== this.run) return;
    this.onState({ on: true, canFlip: cams.length > 1 });
    this.capture();
    this.timer = setInterval(() => this.capture(), 1000 / this.fps);
  }

  async flip() {
    this.facing = this.facing === "environment" ? "user" : "environment";
    if (this.on) await this.start();
  }

  stop() {
    this.run++;
    clearInterval(this.timer);
    this.timer = null;
    const wasOn = this.on;
    this.stream?.getTracks().forEach((t) => t.stop()); // turns the camera light off
    this.stream = null;
    this.video.srcObject = null;
    if (wasOn) this.onState({ on: false, canFlip: false });
  }

  capture() {
    const { videoWidth: w, videoHeight: h } = this.video;
    if (!w || !h) return;
    const scale = Math.min(1, this.maxSide / Math.max(w, h));
    this.canvas.width = Math.round(w * scale);
    this.canvas.height = Math.round(h * scale);
    this.canvas.getContext("2d").drawImage(this.video, 0, 0, this.canvas.width, this.canvas.height);
    const data = this.canvas.toDataURL("image/jpeg", this.quality).split(",")[1];
    this.send({ type: "image", mime_type: "image/jpeg", data });
  }
}
