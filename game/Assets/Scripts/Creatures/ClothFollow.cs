using UnityEngine;

/// <summary>
/// 우주인의 옷자락 뼈(Cloth_FL_1 …)를 허벅지에 맞춰 돌린다. 앞자락은 앞으로 든 허벅지를, 뒷자락은 뒤로 뻗은 허벅지를 따라가서 다리가 천을 뚫지 않는다.
/// 뼈대가 있는 물체(Animator가 붙은 곳)에 하나 붙인다. 뼈를 이름으로 찾으므로 옷자락이 없는 사람에게 붙어 있어도 된다.
/// 쉬는 자세는 Awake에서 읽는다. 그래서 Animator가 자세를 바꾸기 전, 프리팹의 원래 자세여야 한다.
/// </summary>
[DisallowMultipleComponent]
public class ClothFollow : MonoBehaviour
{
    [Tooltip("옆으로 벌린 다리를 따라가는 정도")] public float side = 0.7f;
    [Tooltip("무릎을 굽힐 때 뒷자락 아랫단이 밀려나는 정도")] public float kneePush = 0.25f;
    [Tooltip("따라가는 빠르기. 클수록 바로 붙는다")] public float speed = 18f;

    class Flap { public Transform upper, lower; public Quaternion upperRest, lowerRest, now = Quaternion.identity; public float push; public int leg; public float sign; }
    class Leg { public Transform thigh, shin; public Quaternion thighRest, shinRest; }

    Transform hips; Leg[] legs; readonly System.Collections.Generic.List<Flap> flaps = new System.Collections.Generic.List<Flap>();
    Vector3 down, forward, right;   // 골반 좌표

    void Awake()
    {
        hips = Find("Hips"); if (hips == null) { enabled = false; return; }
        legs = new Leg[2]; Vector3 d = Vector3.zero, f = Vector3.zero; var inv = Quaternion.Inverse(hips.rotation);
        for (int i = 0; i < 2; i++)
        {
            string s = i == 0 ? "L" : "R"; var t = Find("UpperLeg_" + s); var k = Find("LowerLeg_" + s); var a = Find("Foot_" + s); var toe = Find("Toe_" + s);
            if (!t || !k || !a || !toe) { enabled = false; return; }
            legs[i] = new Leg { thigh = t, shin = k, thighRest = inv * t.rotation, shinRest = Quaternion.Inverse(t.rotation) * k.rotation };
            d += inv * (a.position - t.position); f += inv * (toe.position - a.position);
            foreach (var g in new[] { "F", "B" })
            {
                var u = Find("Cloth_" + g + s + "_1"); if (!u) continue; var l = Find("Cloth_" + g + s + "_2");
                flaps.Add(new Flap { upper = u, lower = l, upperRest = inv * u.rotation, lowerRest = l ? l.localRotation : Quaternion.identity, leg = i, sign = g == "F" ? 1f : -1f });
            }
        }
        down = d.normalized; forward = Vector3.ProjectOnPlane(f, down).normalized; right = Vector3.Cross(forward, down);
        if (flaps.Count == 0) enabled = false;
    }

    void LateUpdate()
    {
        float k = 1f - Mathf.Exp(-speed * Time.deltaTime); var inv = Quaternion.Inverse(hips.rotation);
        foreach (var c in flaps)
        {
            var leg = legs[c.leg]; Vector3 v = inv * leg.thigh.rotation * Quaternion.Inverse(leg.thighRest) * down;
            float x = Vector3.Dot(v, forward), y = Vector3.Dot(v, right) * side, z = Vector3.Dot(v, down);
            if (x * c.sign <= 0f) { x = 0f; z = Mathf.Sqrt(Mathf.Max(0.05f, 1f - y * y)); }
            c.now = Quaternion.Slerp(c.now, Quaternion.FromToRotation(down, (forward * x + right * y + down * z).normalized), k);
            c.upper.rotation = hips.rotation * c.now * c.upperRest;
            if (!c.lower) continue;
            float bend = c.sign < 0f && Vector3.Dot(v, forward) < 0.3f ? Quaternion.Angle(Quaternion.identity, Quaternion.Inverse(leg.thigh.rotation) * leg.shin.rotation * Quaternion.Inverse(leg.shinRest)) * kneePush : 0f;
            c.push = Mathf.Lerp(c.push, bend, k); c.lower.localRotation = c.lowerRest;
            c.lower.rotation = Quaternion.AngleAxis(c.push, hips.rotation * c.now * Vector3.Cross(down, -forward)) * c.lower.rotation;
        }
    }

    Transform Find(string n) { foreach (var t in GetComponentsInChildren<Transform>(true)) if (t.name == n) return t; return null; }
}
