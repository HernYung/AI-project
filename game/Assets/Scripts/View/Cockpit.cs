using RPG.Machines;
using RPG.Player;
using RPG.World;
using UnityEngine;

namespace RPG.FirstPerson
{
    /// <summary>
    /// 차에 타면 자세한 조종석을 눈 자리에 붙이고 차에 있던 거친 조종석을 감춘다. 조종간·막대·발판은 누른 키와 속도를 따라 움직인다. 내리면 되돌린다.
    /// </summary>
    [DefaultExecutionOrder(40)]
    public class Cockpit : MonoBehaviour
    {
        /// <summary>지금 붙어 있는 조종석. 없으면 null.</summary>
        public GameObject Now => now != null ? made[index] : null;
        /// <summary>조종간이 돌아간 정도(-1 왼쪽 ~ 1 오른쪽), 밟은 정도.</summary>
        public float Steer { get; private set; }
        public float Drive { get; private set; }

        private PlayerView view;
        private GameObject[] made;
        private int[][] parts;
        private ViewBank.Cabin now;
        private int index;
        private VehicleController car;
        private Renderer covered;
        private PartMotion motion;
        private float brake, lever, clock, crab;
        private bool driving;

        public void Setup(PlayerView v) { view = v; made = new GameObject[v.Bank.cabins.Length]; parts = new int[made.Length][]; }
        private void OnDisable() => Off();
        private void OnDestroy() { if (made != null) foreach (GameObject g in made) if (g != null) Destroy(g); }

        private void LateUpdate()
        {
            if (view == null) return; VehicleController riding = PlayerState.Riding; if (!ReferenceEquals(riding, car)) { Off(); if (riding != null) On(riding); } if (now == null) return;
            float dt = Time.deltaTime, fast = Mathf.Clamp01(Mathf.Abs(car.Speed) / Mathf.Max(1f, car.topSpeed)); Vector3 want = car.Wish; clock += dt;
            Steer = Mathf.MoveTowards(Steer, want.x, dt * 3.2f); Drive = Mathf.MoveTowards(Drive, want.y, dt * 4f); crab = Mathf.MoveTowards(crab, want.z, dt * 4f); brake = Mathf.MoveTowards(brake, car.Braking ? 1f : 0f, dt * 6f); if (Mathf.Abs(want.y) > 0.1f) lever = Mathf.MoveTowards(lever, want.y < 0f ? 1f : 0f, dt * 3f); // 뒤로 갈 때 변속기를 젖힌다
            if (!driving) { if (clock < 2.3f && Mathf.Abs(want.x) + Mathf.Abs(want.y) < 0.1f) return; driving = true; } // 켜지는 동작이 끝나거나 바로 몰기 시작하면
            float tremble = (Mathf.PerlinNoise(clock * 9f, 3f) - 0.5f) * 2.4f * fast * RPG.Core.PlayerFeel.Shake, turn = Steer * Mathf.Lerp(1f, 0.45f, fast); // 빠를수록 적게 꺾는다
            for (int i = 0; i < now.controls.Length; i++)
            {
                int p = parts[index][i]; if (p < 0) continue; ViewBank.Control c = now.controls[i]; Vector3 e;
                if (c.stick) { float side = Mathf.Clamp(turn + crab, -1f, 1f); e = new Vector3(side * c.max + tremble, Drive * c.max, 0f); } // 두 막대: 앞뒤와 옆으로 눕는다
                else if (c.part == "Lever") e = Around(c.axis, lever * (Mathf.Abs(c.min) > Mathf.Abs(c.max) ? c.min : c.max));
                else if (c.part == "PedalR") e = Around(c.axis, Mathf.Abs(Drive) * c.max); else if (c.part == "PedalL") e = Around(c.axis, brake * c.max);
                else e = Around(c.axis, -turn * c.max + tremble); // 축이 운전자를 보므로 오른쪽이 음수다
                motion.Drive(p, e);
            }
        }

        private void On(VehicleController v)
        {
            car = v; ViewBank.Cabin[] all = view.Bank.cabins; foreach (Transform t in v.GetComponentsInChildren<Transform>(true))
                for (int i = 0; i < all.Length; i++)
                {
                    if (t.name != all[i].replaces || all[i].prefab == null) continue; now = all[i]; index = i; if (made[i] == null) Make(i); GameObject g = made[i]; g.transform.SetParent(v.seat, false); g.transform.localPosition = Vector3.zero; g.transform.localRotation = Quaternion.identity; g.SetActive(true);
                    if (t.TryGetComponent(out covered)) covered.forceRenderingOff = true; motion = g.GetComponent<PartMotion>(); Steer = Drive = brake = lever = clock = crab = 0f; driving = false; motion.Play("Idle", PartMotion.Base, 1f, false, 0f); motion.Play("Start", PartMotion.Hold, 1f, false, 0f, true); return;
                }
        }

        private void Make(int i)
        {
            GameObject g = made[i] = Instantiate(view.Bank.cabins[i].prefab); g.name = view.Bank.cabins[i].prefab.name; MotionData data = g.GetComponent<PartMotion>().data; ViewBank.Control[] c = view.Bank.cabins[i].controls; parts[i] = new int[c.Length]; for (int k = 0; k < c.Length; k++) parts[i][k] = data.Part(c[k].part);
        }

        /// <summary>내렸거나 차가 없어졌다. 조종석은 내 것이라 지우지 않고 떼어 둔다.</summary>
        private void Off()
        {
            if (covered != null) covered.forceRenderingOff = false; covered = null;
            if (now != null) { GameObject g = made[index]; if (g != null) { foreach (int p in parts[index]) if (p >= 0) motion.Release(p, 0f); g.SetActive(false); if (gameObject.activeInHierarchy) g.transform.SetParent(null, false); } else made[index] = null; } now = null; motion = null; car = null;
        }

        /// <summary>한 축으로 도는 각을 Blender의 XYZ 순서 각으로(도). PartMotion.Drive가 이것을 받는다.</summary>
        public static Vector3 Around(Vector3 axis, float degrees)
        {
            axis.Normalize(); float a = degrees * Mathf.Deg2Rad, c = Mathf.Cos(a), s = Mathf.Sin(a), t = 1f - c, x = axis.x, y = axis.y, z = axis.z;
            float r00 = t * x * x + c, r10 = t * x * y + s * z, r20 = t * x * z - s * y, r21 = t * y * z + s * x, r22 = t * z * z + c; return new Vector3(Mathf.Atan2(r21, r22), -Mathf.Asin(Mathf.Clamp(r20, -1f, 1f)), Mathf.Atan2(r10, r00)) * Mathf.Rad2Deg;
        }
    }
}
