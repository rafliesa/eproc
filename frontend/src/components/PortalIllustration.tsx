export function PortalIllustration() {
  return (
    <svg
      aria-hidden="true"
      className="illustration"
      viewBox="0 0 300 172"
      fill="none"
    >
      <defs>
        <linearGradient id="globe" x2=".8" y2="1">
          <stop stopColor="#9087ff" />
          <stop offset="1" stopColor="#4938d7" />
        </linearGradient>
        <pattern id="dots" width="12" height="12" patternUnits="userSpaceOnUse">
          <circle fill="#9393ce" opacity=".36" cx="2" cy="2" r=".9" />
        </pattern>
      </defs>
      <ellipse cx="150" cy="88" rx="145" ry="77" fill="url(#dots)" />
      <ellipse cx="150" cy="85" rx="84" ry="78" fill="#7771ed" opacity=".09" />
      <g transform="rotate(-7 150 80)">
        <rect
          x="78"
          y="34"
          width="136"
          height="102"
          rx="11"
          fill="#a39cff"
          opacity=".35"
        />
        <rect
          x="78"
          y="27"
          width="136"
          height="102"
          rx="11"
          fill="#fdfdff"
          stroke="#bcb8f6"
          strokeWidth="1.6"
        />
        <path d="M79 49h134" stroke="#dbd9fb" strokeWidth="1.5" />
        <path
          d="M91 38h.1m7 0h.1m7 0h.1"
          stroke="#9691eb"
          strokeWidth="4"
          strokeLinecap="round"
        />
        <path
          d="M111 64h73m-73 17h42m-42 17h60m-60 17h35"
          stroke="#dedffe"
          strokeWidth="6"
          strokeLinecap="round"
        />
        <path
          d="M96 64h.1M96 81h.1M96 98h.1M96 115h.1"
          stroke="#9c98f2"
          strokeWidth="7"
          strokeLinecap="round"
        />
      </g>
      <g transform="translate(201 107) rotate(15)">
        <circle r="41" fill="url(#globe)" stroke="white" strokeWidth="4" />
        <g stroke="white" strokeWidth="2.4">
          <circle r="27" />
          <ellipse rx="12" ry="27" />
          <path d="M-27 0h54M-23-14q23 6 46 0M-23 14q23-6 46 0" />
        </g>
      </g>
      <path
        d="M49 65h16m-8-8v16m186-21h12m-6-6v12M126 147h9m-4.5-4.5v9"
        stroke="#9991f5"
        strokeWidth="2.8"
        strokeLinecap="round"
      />
    </svg>
  );
}
