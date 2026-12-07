import React from "react";
import { Composition } from "remotion";
import { TestShort, TestShortProps } from "./TestShort";
import { Qwen4Short } from "./Qwen4Short/Qwen4Short";

const defaultProps: TestShortProps = {
  titulo: "TestShort",
  guion: "",
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="TestShort"
        component={TestShort}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={defaultProps}
      />
      <Composition
        id="Qwen4Short"
        component={Qwen4Short}
        durationInFrames={450}
        fps={30}
        width={1080}
        height={1920}
      />
    </>
  );
};
