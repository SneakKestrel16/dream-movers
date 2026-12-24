import * as THREE from "three";
import type { Member } from "../net/room.ts";
import { QUOTA } from "../sim/types.ts";
import { TEAM_CSS } from "./puppets.ts";

/** The invoice on the easel by the van: forty shut eyes to fill in. */
export class Board {
  readonly mesh: THREE.Mesh<THREE.PlaneGeometry, THREE.MeshBasicMaterial>;
  private readonly c: CanvasRenderingContext2D;
  private readonly map: THREE.CanvasTexture;
  private shown = "";

  constructor() {
    const canvas = document.createElement("canvas");
    canvas.width = 1024;
    canvas.height = 700;
    this.c = canvas.getContext("2d")!;
    this.map = new THREE.CanvasTexture(canvas);
    this.map.colorSpace = THREE.SRGBColorSpace;
    this.map.anisotropy = 8;
    this.mesh = new THREE.Mesh(
      new THREE.PlaneGeometry(1.92, 1.32),
      new THREE.MeshBasicMaterial({ map: this.map, toneMapped: false }),
    );
    this.mesh.material.color.setScalar(0.17); // lit by one small lamp
    this.mesh.name = "board";
  }

  dispose(): void {
    this.map.dispose();
    this.mesh.material.dispose();
    this.mesh.geometry.dispose();
  }

  draw(bank: number, night: number, members: Member[]): void {
    const key = `${bank}|${night}|${members.map((m) => m.name + m.face).join()}`;
    if (key === this.shown) return;
    this.shown = key;
    const { c } = this;
    c.fillStyle = "#f4e8cb";
    c.fillRect(0, 0, 1024, 700);
    c.fillStyle = "#3a2419";
    c.textBaseline = "alphabetic";
    c.font = "64px Caprasimo, Georgia, serif";
    c.fillText("NOD & SONS", 48, 86);
    c.font = "30px Caprasimo, Georgia, serif";
    c.fillText(`Job: Mr. W. Pim, night ${night}`, 50, 132);
    c.textAlign = "right";
    c.font = "92px Caprasimo, Georgia, serif";
    c.fillStyle = bank >= QUOTA ? "#3b7d44" : "#b23c26";
    c.fillText(`${bank}`, 976, 104);
    c.font = "26px Caprasimo, Georgia, serif";
    c.fillText(bank >= QUOTA ? "enough: ring the bell" : `of ${QUOTA} winks`, 976, 138);
    c.textAlign = "left";
    c.lineCap = "round";
    for (let i = 0; i < QUOTA; i++) {
      const x = 92 + (i % 10) * 93;
      const y = 212 + Math.floor(i / 10) * 88;
      const paid = i < bank;
      c.strokeStyle = paid ? "#c9791f" : "rgba(58,36,25,.22)";
      c.lineWidth = paid ? 8 : 4;
      c.beginPath();
      c.moveTo(x - 28, y - 8);
      c.quadraticCurveTo(x, y + 20, x + 28, y - 8);
      for (const [dx, dy, tx, ty] of [
        [-17, 3, -23, 14],
        [0, 7, 0, 21],
        [17, 3, 23, 14],
      ]) {
        c.moveTo(x + dx, y + dy);
        c.lineTo(x + tx, y + ty);
      }
      c.stroke();
    }
    c.font = "30px Caprasimo, Georgia, serif";
    let x = 50;
    for (const m of members) {
      c.fillStyle = TEAM_CSS[m.face];
      c.beginPath();
      c.arc(x + 13, 640, 13, 0, 7);
      c.fill();
      c.fillStyle = "#3a2419";
      c.fillText(m.name, x + 36, 651);
      x += c.measureText(m.name).width + 70;
    }
    this.map.needsUpdate = true;
  }
}
