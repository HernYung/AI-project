using System;
using UnityEngine;

namespace RPG.Machines
{
    /// <summary>동작 도중에 나는 것: 불꽃, 김, 번쩍임, 쿵, 삑.</summary>
    public enum FxCue { Spark, Steam, Flash, Thud, Beep }

    /// <summary>부품 하나의 열쇠 자세들. 값은 Blender 모델 축 그대로다(m, 도, 배율). 배열이 비었으면 그 갈래는 움직이지 않는다.</summary>
    [Serializable]
    public class MotionTrack
    {
        public int part;
        [Tooltip("고른 빠르기. 끄면 천천히 떠서 천천히 멈춘다")] public bool linear;
        public float[] posAt, rotAt, scaleAt;
        public Vector3[] pos, rot, scale;
    }

    [Serializable]
    public class MotionClip
    {
        public string name;
        public float length;
        public bool loop;
        public MotionTrack[] tracks;
        public float[] cueAt;
        public FxCue[] cues;
        [Tooltip("PartMotion.points의 번호")] public int[] cuePoint;
    }

    /// <summary>움직이는 부품의 쉬는 자세와 축. move = 거울 뒤집은 Blender 축에서 Unity 부모 축으로, unit = 부모 축에서 1m의 길이.</summary>
    [Serializable]
    public struct MotionPart { public string name; public Vector3 pos, scale; public Quaternion rot, move; public float unit; }

    /// <summary>motion.json을 구운 것. MachineCatalog가 만들고 같은 프리팹은 하나를 함께 쓴다.</summary>
    public class MotionData : ScriptableObject
    {
        public MotionPart[] parts = Array.Empty<MotionPart>();
        public MotionClip[] clips = Array.Empty<MotionClip>();

        public int Find(string clip) { for (int i = 0; i < clips.Length; i++) if (clips[i].name == clip) return i; return -1; }
        public int Part(string part) { for (int i = 0; i < parts.Length; i++) if (parts[i].name == part) return i; return -1; }
    }
}
