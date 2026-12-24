using System.Collections.Generic;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 실내 상자(이 물체의 로컬 좌표). 안에서는 안개와 비가 보이지 않고, 창밖으로는 그대로 보인다. blocksFog를 끄면 비만 막는 지붕이다(배 밑, 차양).
    /// 카메라에 가까운 것만 골라 셰이더에 넘긴다(Shaders/Indoor.hlsl).
    /// </summary>
    public class Indoor : MonoBehaviour
    {
        public const int Max = 16;
        public Vector3 center, size = Vector3.one * 4f;
        public bool blocksFog = true;

        private static readonly List<Indoor> all = new List<Indoor>(32);
        private static readonly Matrix4x4[] boxes = new Matrix4x4[Max];
        private static readonly int BoxesId = Shader.PropertyToID("_RpgIndoor"), InfoId = Shader.PropertyToID("_RpgIndoorInfo");
        /// <summary>카메라가 실내에 있는 정도 0~1. 부드럽게 바뀐다. 소리를 줄이거나 둘레 빛을 지키는 데 쓴다.</summary>
        public static float Amount { get; private set; }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { all.Clear(); Amount = 0f; }

        private void OnEnable() => all.Add(this);
        private void OnDisable() => all.Remove(this);

        private Matrix4x4 ToBox => Matrix4x4.TRS(center, Quaternion.identity, size).inverse * transform.worldToLocalMatrix;
        public bool Contains(Vector3 p) { Vector3 q = transform.InverseTransformPoint(p) - center; return Mathf.Abs(q.x) * 2f < size.x && Mathf.Abs(q.y) * 2f < size.y && Mathf.Abs(q.z) * 2f < size.z; }
        /// <summary>그 자리를 품은 실내 상자. 없으면 null.</summary>
        public static Indoor Room(Vector3 p) { foreach (Indoor i in all) if (i.blocksFog && i.Contains(p)) return i; return null; }
        public static bool Inside(Vector3 p) { foreach (Indoor i in all) if (i.blocksFog && i.Contains(p)) return true; return false; }

        /// <summary>DayCycle이 매 프레임 부른다.</summary>
        public static void Refresh(Vector3 eye, float dt)
        {
            int fog = 0, count = 0;
            for (int pass = 0; pass < 2; pass++) // 안개를 막는 것이 앞, 비만 막는 것이 뒤
            {
                foreach (Indoor i in all)
                {
                    if (i.blocksFog != (pass == 0) || count >= Max) continue; float reach = 60f + i.size.magnitude; if ((i.transform.position - eye).sqrMagnitude > reach * reach) continue;
                    boxes[count++] = i.ToBox;
                }
                if (pass == 0) fog = count;
            }
            bool inside = Inside(eye); Amount = Mathf.MoveTowards(Amount, inside ? 1f : 0f, dt * 1.5f);
            Shader.SetGlobalMatrixArray(BoxesId, boxes); Shader.SetGlobalVector(InfoId, new Vector4(fog, count, inside ? 1f : 0f, 0f));
        }

        private void OnDrawGizmosSelected() { Gizmos.matrix = transform.localToWorldMatrix; Gizmos.color = blocksFog ? Color.cyan : Color.blue; Gizmos.DrawWireCube(center, size); }
    }
}
