using System;
using System.Collections.Generic;
using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>
    /// 1인칭 팔. 손목 자리·손 회전·손가락을 받아 두 뼈 IK로 팔을 잇는다. 어느 자리에 어떤 손을 둘지는 ViewModel이 정한다.
    /// 어깨는 화면 밖이므로 팔이 짧으면 어깨를 앞으로 당겨 손이 꼭 닿게 하고, 손목은 정한 각보다 더 꺾지 않는다.
    /// 치수와 손 모양은 WeaponAssembler와 HandGripBaker가 모델에서 재어 넣는다.
    /// </summary>
    public class ArmsRig : MonoBehaviour
    {
        /// <summary>쥔 손: 무기 축에서 본 손 회전, 기준점에서 손목까지, 손가락 마디의 로컬 회전.</summary>
        [Serializable] public class Grip { public Quaternion hand; public Vector3 wrist; public Quaternion[] fingers; }
        /// <summary>팔 하나. offset = 뼈 방향으로 만든 회전에서 실제 뼈 회전까지. thumb = 손 로컬에서 엄지 쪽. frame = 손 로컬에서 손끝 쪽(z)과 손등 쪽(y)을 보는 회전.</summary>
        [Serializable] public class Side { public Transform upper, lower, hand; public Transform[] fingers; public float upperLength, lowerLength; public Quaternion upperOffset, lowerOffset; public Vector3 thumb; public Quaternion frame = Quaternion.identity; }
        /// <summary>이름 붙은 손 모양.</summary>
        [Serializable] public class Shape { public string name; public Quaternion[] right, left; }
        /// <summary>손에 드는 소품(탄, 수류탄). 물리와 스크립트를 뗀 모형에 Handholds가 붙어 있다.</summary>
        [Serializable] public class PropEntry { public string id; public GameObject prefab; }

        private const float WristLimit = 52f;
        [Tooltip("카메라에서 본 오른쪽 어깨(왼쪽은 대칭)")] public Vector3 shoulder = new Vector3(0.20f, -0.25f, -0.10f);
        /// <summary>어깨를 옮기는 만큼(오른쪽 기준, 왼쪽은 대칭). 권총을 쉬며 들 때 ViewModel이 정한다.</summary>
        public Vector3 Shift { get; set; }
        public Side right, left;
        public Grip pistol, rifle, support;
        public Shape[] shapes = Array.Empty<Shape>();
        public PropEntry[] props = Array.Empty<PropEntry>();
        private Transform eye;
        private Dictionary<string, Shape> byName;

        public void Prepare(Transform eyeOf) => eye = eyeOf;

        public Quaternion[] Fingers(string shape, bool isLeft)
        {
            if (byName == null) { byName = new Dictionary<string, Shape>(); foreach (Shape s in shapes) byName[s.name] = s; }
            if (!byName.TryGetValue(shape, out Shape found)) return isLeft ? support.fingers : rifle.fingers; return isLeft ? found.left : found.right;
        }

        /// <summary>오른손 손가락 뼈 i가 검지인가(이름은 한 번만 본다).</summary>
        public bool IsIndex(int i) { if (index == null) { index = new bool[right.fingers.Length]; for (int k = 0; k < index.Length; k++) index[k] = right.fingers[k].name.StartsWith("Index", System.StringComparison.Ordinal); } return index[i]; }
        private bool[] index;

        public GameObject PropOf(string id) { foreach (PropEntry p in props) if (p.id == id) return p.prefab; return null; }

        /// <summary>손끝 방향과 손등 방향(눈 축)으로 손 회전을 만든다.</summary>
        public Quaternion HandTurn(bool isLeft, Vector3 fingers, Vector3 back) => Quaternion.LookRotation(fingers, back) * Quaternion.Inverse((isLeft ? left : right).frame);

        /// <summary>손을 눈 기준 자리에 두고 팔을 잇는다.</summary>
        public void Place(bool isLeft, Vector3 wristAt, Quaternion handTurn, Quaternion[] fingers)
        {
            Side s = isLeft ? left : right; Vector3 from = shoulder + Shift; if (isLeft) from.x = -from.x; Vector3 wrist = eye.TransformPoint(wristAt), anchor = eye.TransformPoint(from); Quaternion hand = eye.rotation * handTurn;
            float a = s.upperLength, b = s.lowerLength, reach = Vector3.Distance(anchor, wrist), most = (a + b) * 0.97f; Vector3 dir = (wrist - anchor) / Mathf.Max(reach, 1e-4f); if (reach > most) { anchor += dir * (reach - most); reach = most; }
            reach = Mathf.Max(reach, Mathf.Abs(a - b) + 0.01f); float along = (a * a - b * b + reach * reach) / (2f * reach), side = Mathf.Sqrt(Mathf.Max(0f, a * a - along * along));
            Vector3 point = hand * (s.frame * Vector3.forward), pole = Vector3.ProjectOnPlane(eye.right * (Mathf.Sign(from.x) * 0.6f) - eye.up - point * 0.7f, dir).normalized, elbow = anchor + dir * along + pole * side;
            // 손목이 너무 꺾이면 팔꿈치를 손 쪽 방향에 맞춰 옮긴다(위팔은 화면 밖이라 조금 떨어져도 보이지 않는다)
            Vector3 fore = (wrist - elbow).normalized; float bend = Vector3.Angle(fore, point); if (bend > WristLimit) { fore = Vector3.RotateTowards(fore, point, (bend - WristLimit) * Mathf.Deg2Rad, 0f); elbow = wrist - fore * b; }
            Vector3 up = (elbow - anchor).normalized; s.upper.SetPositionAndRotation(elbow - up * a, Quaternion.LookRotation(up, pole) * s.upperOffset);
            // 아래팔은 손이 비틀린 만큼만 따라 비틀린다(엄지가 팔과 나란해져도 뒤집히지 않는다)
            fore = (wrist - s.lower.position).normalized; s.lower.rotation = Quaternion.LookRotation(fore, Quaternion.FromToRotation(point, fore) * (hand * s.thumb)) * s.lowerOffset; s.hand.rotation = hand;
            for (int i = 0; i < s.fingers.Length; i++) s.fingers[i].localRotation = fingers[i];
        }
    }
}
