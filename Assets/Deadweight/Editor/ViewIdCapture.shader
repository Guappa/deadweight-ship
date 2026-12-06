Shader "Hidden/Deadweight/ViewIdCapture"
{
    Properties
    {
        [Enum(UnityEngine.Rendering.CullMode)] _CullMode ("Cull", Float) = 2
        [Enum(Off, 0, On, 1)] _ZWrite ("Depth Write", Float) = 1
    }
    SubShader
    {
        Pass
        {
            Cull [_CullMode]
            ZWrite [_ZWrite]
            ZTest LEqual

            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            float4 _ViewId;
            sampler2D _ViewClipTex;
            float4 _ViewClipTex_ST;
            float _ViewClipCutoff;

            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; };

            v2f vert (appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.uv = v.uv * _ViewClipTex_ST.xy + _ViewClipTex_ST.zw;
                return o;
            }

            float4 frag (v2f i) : SV_Target
            {
                if (_ViewClipCutoff > 0) clip(tex2D(_ViewClipTex, i.uv).a - _ViewClipCutoff);
                return _ViewId;
            }
            ENDCG
        }
    }
}
