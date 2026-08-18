import Image from "next/image";

const LOGO_SRC = "/images/quick-us-logo.png";
const LOGO_WIDTH = 1090;
const LOGO_HEIGHT = 275;

type BrandLogoProps = {
  className?: string;
  priority?: boolean;
};

export default function BrandLogo({
  className = "h-9 w-auto",
  priority = false,
}: BrandLogoProps) {
  return (
    <Image
      src={LOGO_SRC}
      alt="Quick.us"
      width={LOGO_WIDTH}
      height={LOGO_HEIGHT}
      priority={priority}
      className={className}
      style={{ width: "auto" }}
    />
  );
}
