import * as THREE from "three";

/**
 * A fixed set of lights. three.js rebuilds every shader when their number changes, which would
 * freeze the game for a moment, so unused ones shine at zero.
 */
export class Lights {
  readonly lamps: THREE.SpotLight[] = [];
  readonly flash = new THREE.PointLight(0xffffff, 0, 7, 1.8);
  private flashFade = 6;

  constructor(scene: THREE.Object3D, mates: boolean) {
    for (let i = 0; i < 4; i++) {
      const lamp = new THREE.SpotLight(0xffe6c0, 0, 17, 0.6, 0.75, 1.7);
      lamp.castShadow = i === 0 || mates;
      lamp.shadow.mapSize.setScalar(i === 0 ? 1536 : 512);
      lamp.shadow.camera.near = 0.12;
      lamp.shadow.bias = -0.0006;
      lamp.shadow.normalBias = 0.025;
      lamp.shadow.radius = 2.5;
      this.lamps.push(lamp);
      scene.add(lamp, lamp.target);
    }
    scene.add(this.flash);
  }

  shine(i: number, on: number, at: THREE.Vector3, to: THREE.Vector3): void {
    const lamp = this.lamps[i];
    lamp.intensity = on;
    lamp.shadow.autoUpdate = on > 0;
    lamp.position.copy(at);
    lamp.target.position.copy(to);
  }

  burst(at: THREE.Vector3Tuple, color: number, power: number, fade = 6): void {
    this.flash.position.set(...at);
    this.flash.color.setHex(color);
    this.flash.intensity = power;
    this.flashFade = fade;
  }

  dispose(): void {
    for (const lamp of this.lamps) lamp.dispose();
    this.flash.dispose();
  }

  update(dt: number): void {
    this.flash.intensity *= Math.exp(-dt * this.flashFade);
  }
}
