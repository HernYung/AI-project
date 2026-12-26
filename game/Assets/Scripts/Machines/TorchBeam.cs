using UnityEngine;

namespace RPG.Machines
{
    /// <summary>
    /// 손전등 빛줄기. 손에서 나가 화면 한가운데의 먼 점을 향한다. 가운데가 밝고 화면 너비의 절반까지 부드럽게 옅어진다(쿠키로 만든다. 8비트로는 어두운 쪽에 계단이 져서 반정밀도로 넣는다).
    /// 멀리 비출 때는 세고 발밑 땅은 덜 비추며(자동차 전조등처럼), 앞이 가까우면 눈이 적응하듯 줄여 하얗게 타지 않게 한다. 되튄 빛이 손과 도구에 조금 닿는다.
    /// 다른 등불의 공용 값(MachineCatalog)은 그대로 두고 손전등만 이 값을 쓴다.
    /// </summary>
    [RequireComponent(typeof(Light)), DefaultExecutionOrder(1000)] // ViewModel이 손을 놓은 뒤에
    public class TorchBeam : MonoBehaviour
    {
        [Tooltip("비춘 면에 닿게 할 밝기")] public float want = 3f;
        [Tooltip("가장 셀 때와 가장 약할 때")] public float most = 4000f, least = 4f;
        [Tooltip("이만큼 앞의 화면 한가운데를 향한다")] public float reach = 20f;
        [Tooltip("손과 도구에 되튀는 빛: 앞이 트였을 때와 코앞이 막혔을 때")] public float openBack = .02f, wallBack = .06f;
        [Tooltip("되튄 빛")] public Light back;
        private const float Cone = 80f; private const int Size = 256, Steps = 12;
        private static readonly Vector2[] Feelers = { Vector2.zero, new Vector2(.12f, 0f), new Vector2(-.12f, 0f), new Vector2(0f, .08f), new Vector2(0f, -.05f), new Vector2(.5f, 0f), new Vector2(-.5f, 0f) }; // 뒤의 둘은 옆의 가까운 벽이 타지 않게만 본다
        private static readonly RaycastHit[] hits = new RaycastHit[12];
        private static readonly Texture2D[] shapes = new Texture2D[Steps + 1];
        private Light lamp; private bool was; private float far, power;

        /// <summary>차가운 흰 빛.</summary>
        public static void Fit(Light l)
        {
            var cool = new Color(.84f, .92f, 1f); l.type = LightType.Spot; l.range = 70f; l.color = cool; l.spotAngle = Cone; l.innerSpotAngle = Cone - 6f;
            var g = new GameObject("Bounce"); g.transform.SetParent(l.transform, false); Light b = g.AddComponent<Light>(); b.type = LightType.Point; b.range = .9f; b.color = cool; b.shadows = LightShadows.None; b.enabled = false;
            TorchBeam t = l.gameObject.AddComponent<TorchBeam>(); t.back = b; l.intensity = 60f; b.intensity = t.openBack;
        }

        private void Awake() => lamp = GetComponent<Light>();

        private void LateUpdate()
        {
            Camera cam = Camera.main; bool mine = cam != null && cam.transform.root == transform.root; if (back != null) back.enabled = lamp.enabled && mine; if (!lamp.enabled) { was = false; return; }
            Vector3 ahead = transform.parent.forward; if (mine) ahead = Vector3.RotateTowards(ahead, (cam.transform.position + cam.transform.forward * reach - transform.position).normalized, 25f * Mathf.Deg2Rad, 0f); // 넣고 꺼내는 동안에는 손을 따라간다
            transform.rotation = Quaternion.LookRotation(ahead, mine ? cam.transform.up : Vector3.up);
            float d, goal = Goal(out d), k = was ? Mathf.Exp(-9f * Time.deltaTime) : 0f; far = Mathf.Lerp(d, far, k); power = Mathf.Lerp(goal, power, k); was = true;
            lamp.intensity = power; lamp.cookie = Shape(Mathf.RoundToInt(Mathf.SmoothStep(0f, 1f, (far - 6f) / 8f) * Steps));
            if (back != null) { back.intensity = Mathf.Lerp(wallBack, openBack, (far - 1f) / 9f); if (mine) back.transform.position = transform.position - ahead * .10f + cam.transform.up * .16f - cam.transform.right * .10f; }
        }

        /// <summary>다섯 갈래로 앞을 더듬어 알맞은 세기를 고른다. 비스듬한 땅은 더, 마주 선 벽은 덜. 든 사람과 도구는 뺀다.</summary>
        private float Goal(out float dist)
        {
            float sum = 0f, away = 0f, low = most; Transform me = transform.root; int core = Feelers.Length - 2;
            for (int j = 0; j < Feelers.Length; j++)
            {
                Vector2 f = Feelers[j];
                Vector3 dir = transform.TransformDirection(new Vector3(f.x, f.y, 1f)).normalized; float near = 60f, face = 1f; int n = Physics.RaycastNonAlloc(transform.position, dir, hits, near, ~0, QueryTriggerInteraction.Ignore);
                for (int i = 0; i < n; i++) if (hits[i].transform.root != me && hits[i].distance < near) { near = hits[i].distance; face = Mathf.Abs(Vector3.Dot(hits[i].normal, dir)); }
                if (j >= core) { low = Mathf.Min(low, Mathf.Max(least, 3f * want * near * near / Mathf.Max(face, .12f))); continue; }
                float g = Mathf.Clamp(want * near * near / Mathf.Max(face, .12f), least, most); sum += Mathf.Log(g); away += Mathf.Log(Mathf.Max(near, .3f)); low = Mathf.Min(low, g);
            }
            dist = Mathf.Exp(away / core); return Mathf.Min(Mathf.Exp(sum / core), low * 10f); // 가는 기둥 하나가 어둡게 만들지 않되, 그 기둥이 타지도 않게
        }

        private static float Grain(int x, int y) { float v = Mathf.Sin(x * 12.9898f + y * 78.233f) * 43758.547f; return v - Mathf.Floor(v); }

        /// <summary>빛 모양. 0은 둥근 빛(가까운 벽), Steps는 가운데 아래를 거리에 맞춰 덜 비추는 빛(먼 땅).</summary>
        private static Texture2D Shape(int step)
        {
            if (shapes[step] != null) return shapes[step];
            var t = new Texture2D(Size, Size, TextureFormat.RGBAHalf, false, true) { name = "TorchShape" + step, wrapMode = TextureWrapMode.Clamp, hideFlags = HideFlags.DontSave }; var px = new Color[Size * Size]; float edge = Mathf.Tan(Cone * .5f * Mathf.Deg2Rad), w = step / (float)Steps;
            for (int y = 0; y < Size; y++) for (int x = 0; x < Size; x++)
            {
                float u = ((x + .5f) / Size * 2f - 1f) * edge, v = ((y + .5f) / Size * 2f - 1f) * edge, a = Mathf.Atan(Mathf.Sqrt(u * u + v * v)) * Mathf.Rad2Deg, down = Mathf.Atan(-v) * Mathf.Rad2Deg;
                float p = (.78f * Mathf.Exp(-a * a / 225f) + .22f * Mathf.Exp(-a * a / 800f)) * Mathf.Pow(Mathf.SmoothStep(1f, 0f, (a - 20f) / 20f), 1.5f); if (down > 5f) p *= Mathf.Lerp(1f, Mathf.Pow(5f / down, 1.9f), w);
                p = Mathf.Max(0f, p + (Grain(x, y) - .5f) / 1023f); px[y * Size + x] = new Color(p, p, p, p); // 쿠키 판이 10비트라 흩뜨려 두지 않으면 어두운 땅에 나이테가 보인다
            }
            t.SetPixels(px); t.Apply(false, true); return shapes[step] = t;
        }
    }
}
