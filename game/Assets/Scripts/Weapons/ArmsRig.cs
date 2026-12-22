using System;
using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>
    /// 1인칭 팔을 무기에 붙이는 두 뼈 IK. 손 모양과 손목 자리는 모델에 든 자세(GripPistol, GripRifleR, GripRifleL)와
    /// 기준점(P_Weapon_R, P_Support_L)에서 WeaponAssembler가 재어 넣는다. 어깨는 화면 밖이므로 팔이 짧으면 어깨를 앞으로 당겨 손이 꼭 닿게 한다.
    /// </summary>
    public class ArmsRig : MonoBehaviour
    {
        /// <summary>쥔 손: 무기 축에서 본 손 회전, 기준점에서 손목까지, 손가락 마디의 로컬 회전.</summary>
        [Serializable] public class Grip { public Quaternion hand; public Vector3 wrist; public Quaternion[] fingers; }
        /// <summary>팔 하나. offset = 뼈 방향으로 만든 회전에서 실제 뼈 회전까지. thumb = 손 로컬에서 엄지 쪽.</summary>
        [Serializable] public class Side { public Transform upper, lower, hand; public Transform[] fingers; public float upperLength, lowerLength; public Quaternion upperOffset, lowerOffset; public Vector3 thumb; }

        [Tooltip("카메라에서 본 오른쪽 어깨(왼쪽은 대칭)")] public Vector3 shoulder = new Vector3(0.20f, -0.25f, -0.10f);
        public Side right, left;
        public Grip pistol, rifle, support;
        private Transform eye;

        public void Prepare(Transform eyeOf) => eye = eyeOf;

        /// <summary>두 손을 무기에 붙인다. busy = 장전 자세 정도(왼손이 탄창으로 간다).</summary>
        public void Solve(Gun gun, float busy)
        {
            Transform root = gun.transform; WeaponModel m = gun.model; Vector3 at = m.handL.position;
            if (busy > 0f) at = Vector3.Lerp(at, m.magazine != null ? root.TransformPoint(m.magCenter + m.MagazineOffset) : m.breech.position - root.up * 0.06f, busy);
            Place(right, gun.data.slot == 1 ? pistol : rifle, root.position, root.rotation, shoulder); Place(left, support, at, root.rotation, new Vector3(-shoulder.x, shoulder.y, shoulder.z));
        }

        private void Place(Side s, Grip g, Vector3 at, Quaternion axes, Vector3 from)
        {
            Vector3 wrist = at + axes * g.wrist, anchor = eye.TransformPoint(from); Quaternion hand = axes * g.hand;
            float a = s.upperLength, b = s.lowerLength, reach = Vector3.Distance(anchor, wrist), most = (a + b) * 0.97f; Vector3 dir = (wrist - anchor) / Mathf.Max(reach, 1e-4f); if (reach > most) { anchor += dir * (reach - most); reach = most; }
            reach = Mathf.Max(reach, Mathf.Abs(a - b) + 0.01f); float along = (a * a - b * b + reach * reach) / (2f * reach), side = Mathf.Sqrt(Mathf.Max(0f, a * a - along * along));
            Vector3 pole = Vector3.ProjectOnPlane(eye.right * Mathf.Sign(from.x) * 0.6f - eye.up, dir).normalized, elbow = anchor + dir * along + pole * side;
            s.upper.SetPositionAndRotation(anchor, Quaternion.LookRotation(elbow - anchor, pole) * s.upperOffset);
            s.lower.rotation = Quaternion.LookRotation(wrist - s.lower.position, hand * s.thumb) * s.lowerOffset; s.hand.rotation = hand;
            for (int i = 0; i < s.fingers.Length; i++) s.fingers[i].localRotation = g.fingers[i];
        }
    }
}
